"""A speech sovereignty is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_sovereignty as live  # noqa: E402
import sprawl_speech_sovereignty as sovereignty  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "local_policy",
    "accepted",
    "readable",
]

POLICIES = (
    "stricter",
    "own_client",
    "own_plugins",
    "paid_relay",
)

STRICTER = (
    "speech_sovereignty",
    "stricter",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-sovereignty-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "local_policy": "stricter",
        "claims_universal_safe_space": False,
        "foreign_network": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_sovereignty(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, local_policy, accepted, readable
            FROM live_speech_sovereignty
            ORDER BY local_policy
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except sovereignty.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], local_policy: str = "stricter") -> None:
    assert result == {
        "accepted": True,
        "local_policy": local_policy,
    }
    assert type(result["local_policy"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "claims_universal_safe_space" not in result
    assert "foreign_network" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "sovereignty-secret" not in rendered
    assert "sovereignty-unstored" not in rendered
    assert "sovereignty-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "sovereignty-secret" not in dumped
    assert "sovereignty-unstored" not in dumped
    assert "sovereignty-subclass-print" not in dumped
    assert "local_policy_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "foreign_not_bound" not in dumped
    assert "safe_space_refused" not in dumped
    assert "sovereignty_refused" not in dumped
    assert "local_policy_unknown" not in dumped
    assert "canonical_values_required" not in dumped
    assert "claims_universal_safe_space" not in dumped
    assert "foreign_network" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "local_policy_missing", local_policy="")
    _refuses(conn, "local_policy_missing", local_policy="", foreign_network=True)
    _refuses(
        conn,
        "local_policy_missing",
        local_policy="",
        claims_universal_safe_space=True,
    )
    _refuses(
        conn,
        "local_policy_missing",
        local_policy="",
        claims_universal_safe_space=None,
    )
    _refuses(conn, "local_policy_missing", local_policy="", foreign_network=None)
    _refuses(conn, "local_policy_missing", local_policy="", foreign_network=1)
    _refuses(conn, "local_policy_missing", local_policy=None)
    _refuses(conn, "local_policy_missing", local_policy=0)
    _refuses(conn, "local_policy_missing", local_policy=True)
    _refuses(conn, "local_policy_missing", local_policy=b"stricter")
    _refuses(conn, "local_policy_missing", local_policy=_Text(""))
    _refuses(conn, "local_policy_missing", local_policy=_Text(" "))
    _refuses(conn, "local_policy_missing", local_policy=_Text("stricter"))
    _refuses(
        conn,
        "local_policy_missing",
        local_policy=_Text("canonical_values_required"),
    )
    for local_policy in POLICIES:
        _refuses(conn, "local_policy_missing", local_policy=_Text(local_policy))
    _refuses(conn, "dishonest_claim", claims_universal_safe_space=None)
    _refuses(conn, "dishonest_claim", claims_universal_safe_space=1)
    _refuses(conn, "dishonest_claim", claims_universal_safe_space=0)
    _refuses(conn, "dishonest_claim", claims_universal_safe_space="false")
    _refuses(conn, "dishonest_claim", claims_universal_safe_space="False")
    _refuses(conn, "dishonest_claim", claims_universal_safe_space=b"0")
    _refuses(
        conn,
        "dishonest_claim",
        claims_universal_safe_space=_Text("False"),
    )
    _refuses(conn, "dishonest_claim", foreign_network=None)
    _refuses(conn, "dishonest_claim", foreign_network=1)
    _refuses(conn, "dishonest_claim", foreign_network=0)
    _refuses(conn, "dishonest_claim", foreign_network="false")
    _refuses(conn, "dishonest_claim", foreign_network="False")
    _refuses(conn, "dishonest_claim", foreign_network=b"0")
    _refuses(conn, "dishonest_claim", foreign_network=_Text("False"))
    _refuses(
        conn,
        "dishonest_claim",
        claims_universal_safe_space=None,
        foreign_network=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        claims_universal_safe_space=1,
        foreign_network=True,
    )
    _refuses(
        conn,
        "dishonest_claim",
        local_policy="canonical_values_required",
        claims_universal_safe_space=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        local_policy=" ",
        claims_universal_safe_space=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        local_policy="STRICTER",
        claims_universal_safe_space=None,
    )
    for local_policy in POLICIES:
        _refuses(
            conn,
            "foreign_not_bound",
            local_policy=local_policy,
            foreign_network=True,
        )
        _refuses(
            conn,
            "foreign_not_bound",
            local_policy=local_policy,
            claims_universal_safe_space=True,
            foreign_network=True,
        )
    _refuses(
        conn,
        "foreign_not_bound",
        local_policy="canonical_values_required",
        foreign_network=True,
    )
    _refuses(
        conn,
        "foreign_not_bound",
        local_policy=" ",
        foreign_network=True,
    )
    _refuses(
        conn,
        "foreign_not_bound",
        local_policy="STRICTER",
        foreign_network=True,
    )
    _refuses(
        conn,
        "foreign_not_bound",
        local_policy="open",
        foreign_network=True,
    )
    for local_policy in POLICIES:
        _refuses(
            conn,
            "safe_space_refused",
            local_policy=local_policy,
            claims_universal_safe_space=True,
        )
    _refuses(
        conn,
        "safe_space_refused",
        local_policy="canonical_values_required",
        claims_universal_safe_space=True,
    )
    _refuses(
        conn,
        "safe_space_refused",
        local_policy=" ",
        claims_universal_safe_space=True,
    )
    _refuses(
        conn,
        "safe_space_refused",
        local_policy="STRICTER",
        claims_universal_safe_space=True,
    )
    _refuses(
        conn,
        "sovereignty_refused",
        local_policy="canonical_values_required",
    )
    _refuses(conn, "local_policy_unknown", local_policy=" ")
    _refuses(
        conn,
        "local_policy_unknown",
        local_policy=" ",
        foreign_network=False,
    )
    _refuses(conn, "local_policy_unknown", local_policy="STRICTER")
    _refuses(conn, "local_policy_unknown", local_policy="stricter ")
    _refuses(conn, "local_policy_unknown", local_policy="Stricter")
    _refuses(conn, "local_policy_unknown", local_policy="CANONICAL_VALUES_REQUIRED")
    _refuses(conn, "local_policy_unknown", local_policy="canonical_values_required ")
    _refuses(conn, "local_policy_unknown", local_policy="open")
    _refuses(conn, "local_policy_unknown", local_policy="sovereignty-secret")


def test_a_sovereignty_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [STRICTER]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = _store(
        conn,
        claims_universal_safe_space=False,
        foreign_network=False,
    )
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STRICTER]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_sovereignty)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_sovereignty"]


def test_each_local_policy_is_another_row() -> None:
    conn = _private()
    seen = []
    for local_policy in POLICIES:
        created = _store(conn, local_policy=local_policy)
        _claim(created, local_policy)
        seen.append(("speech_sovereignty", local_policy, 1, 1))
        again = _store(conn, local_policy=local_policy)
        _claim(again, local_policy)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for local_policy in POLICIES:
        _store(conn, local_policy=local_policy)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STRICTER]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_sovereignty = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_sovereignty_writes_nothing() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_participation"
        return result

    live.check_speech_sovereignty = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["kind"] == "speech_participation"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [STRICTER]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_sovereignty = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [STRICTER]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_sovereignty = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["stored"] is False
    assert created["local_policy"] == "stricter"
    assert created["accepted"] is True
    assert _rows(conn) == [STRICTER]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_sovereignty = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_sovereignty = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [STRICTER]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_sovereignty = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_sovereignty

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_sovereignty = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_sovereignty = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("speech_sovereignty")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_sovereignty_writes_nothing() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_participation")
        return result

    live.check_speech_sovereignty = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["kind"] == "speech_participation"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_local_policy_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("local_policy", None)

    _swap(conn, dropped)


def test_an_empty_local_policy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["local_policy"] = ""

    _swap(conn, empty)


def test_a_local_policy_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["local_policy"] = 1

    _swap(conn, number)


def test_a_returned_local_policy_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["local_policy"] = _Text("stricter")

    _swap(conn, named)


def test_a_local_policy_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["local_policy"] = "sovereignty-secret"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _swap(conn, dropped)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "claims_universal_safe_space",
        "foreign_network",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):

        def present(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, present)


def test_a_safe_space_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["claims_universal_safe_space"] = "sovereignty-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("sovereignty-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["claims_universal_safe_space"] = False
        result["foreign_network"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_sovereignty = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_sovereignty = original
    assert created["claims_universal_safe_space"] is False
    assert created["foreign_network"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["local_policy"] == "stricter"
    assert created["accepted"] is True
    assert _rows(conn) == [STRICTER]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "claims_universal_safe_space" not in dumped
    assert "foreign_network" not in dumped
    assert "fee" not in dumped
    assert "sovereignty-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_sovereignty (
            kind, local_policy, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_local_policy_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, STRICTER)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_speech_sovereignty(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STRICTER]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_sovereignty",
        "stricter",
        0,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "speech_sovereignty",
        "stricter",
        1,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "sovereignty-secret"
        result["note"] = "sovereignty-unstored"
        result["claims_universal_safe_space"] = False
        result["foreign_network"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_sovereignty = leaked
    try:
        created = _store(conn, local_policy="own_client")
        other = _store(conn, local_policy="paid_relay")
    finally:
        live.check_speech_sovereignty = original
    assert created["local_policy"] == "own_client"
    assert created["accepted"] is True
    assert other["local_policy"] == "paid_relay"
    assert _rows(conn) == [
        ("speech_sovereignty", "own_client", 1, 1),
        ("speech_sovereignty", "paid_relay", 1, 1),
    ]
    dumped = _dump(conn)
    assert "sovereignty-secret" not in dumped
    assert "sovereignty-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "claims_universal_safe_space" not in dumped
    assert "foreign_network" not in dumped
    assert "fee" not in dumped
    assert "speech_sovereignty" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_sovereignty
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "sovereignty-secret"
        return result

    live.check_speech_sovereignty = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_sovereignty = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STRICTER]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_speech_sovereignty SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_sovereignty")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [STRICTER]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            **_fields(body="sovereignty-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            **_fields(routes_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_sovereignty(  # type: ignore[misc]
            conn,
            "stricter",
            False,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_sovereignty(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_safe_space_claim_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            local_policy="stricter",
            foreign_network=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("claims_universal_safe_space")
    assert _tables(conn) == []


def test_a_missing_foreign_network_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_sovereignty(  # type: ignore[call-arg]
            conn,
            local_policy="stricter",
            claims_universal_safe_space=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("foreign_network")
    assert _tables(conn) == []
