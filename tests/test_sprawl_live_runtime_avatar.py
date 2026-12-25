"""A runtime avatar claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_avatar as live  # noqa: E402
import sprawl_runtime_avatar as avatar  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "claim",
    "accepted",
    "readable",
]

CLAIMS = (
    "accountable_identity",
    "control_without_ownership",
    "grant_revocable",
    "inventory_separate",
    "local_presentation",
)

LOCAL = (
    "runtime_avatar",
    "local_presentation",
    1,
    1,
)


def _row(claim: str) -> tuple[object, ...]:
    return ("runtime_avatar", claim, 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-avatar-")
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
        "claim": "local_presentation",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_avatar(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, claim, accepted, readable
            FROM live_runtime_avatar
            ORDER BY claim
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except avatar.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], claim: str = "local_presentation") -> None:
    assert result == {
        "accepted": True,
        "claim": claim,
    }
    assert type(result["claim"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "stored" not in result
    assert "kind" not in result
    assert "readable" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "avatar-secret" not in rendered
    assert "avatar-unstored" not in rendered
    assert "avatar-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "avatar-secret" not in dumped
    assert "avatar-unstored" not in dumped
    assert "avatar-subclass-print" not in dumped
    assert "claim_missing" not in dumped
    assert "not_identity" not in dumped
    assert "not_default" not in dumped
    assert "actor_hidden" not in dumped
    assert "ownership_unchanged" not in dumped
    assert "not_reassignment" not in dumped
    assert "claim_unknown" not in dumped
    assert "canonical_identity" not in dumped
    assert "default_avatar" not in dumped
    assert "hide_actor" not in dumped
    assert "control_is_ownership" not in dumped
    assert "grant_reassigns_identity" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "claim_missing", claim="")
    _refuses(conn, "claim_missing", claim=_Text(""))
    _refuses(conn, "claim_missing", claim=None)
    _refuses(conn, "claim_missing", claim=0)
    _refuses(conn, "claim_missing", claim=True)
    _refuses(conn, "claim_missing", claim=b"local_presentation")
    _refuses(conn, "not_identity", claim="canonical_identity")
    _refuses(conn, "not_identity", claim=_Text("canonical_identity"))
    _refuses(conn, "not_default", claim="default_avatar")
    _refuses(conn, "not_default", claim=_Text("default_avatar"))
    _refuses(conn, "actor_hidden", claim="hide_actor")
    _refuses(conn, "actor_hidden", claim=_Text("hide_actor"))
    _refuses(conn, "ownership_unchanged", claim="control_is_ownership")
    _refuses(conn, "ownership_unchanged", claim=_Text("control_is_ownership"))
    _refuses(conn, "not_reassignment", claim="grant_reassigns_identity")
    _refuses(conn, "not_reassignment", claim=_Text("grant_reassigns_identity"))
    _refuses(conn, "claim_unknown", claim="paused")
    _refuses(conn, "claim_unknown", claim=_Text("paused"))
    _refuses(conn, "claim_unknown", claim="local_presentation ")
    _refuses(conn, "claim_unknown", claim=" ")
    _refuses(conn, "claim_unknown", claim="Local_presentation")


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [LOCAL]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOCAL]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_avatar)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_avatar"]


def test_five_claims_are_five_rows() -> None:
    conn = _private()
    for claim in CLAIMS:
        stored = _store(conn, claim=claim)
        _claim(stored, claim)
    assert _rows(conn) == [_row(claim) for claim in CLAIMS]
    before = _dump(conn)
    changes = conn.total_changes
    for claim in CLAIMS:
        again = _store(conn, claim=claim)
        _claim(again, claim)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row(claim) for claim in CLAIMS]


def test_a_string_subclass_of_an_accepted_claim_is_history_rewrite() -> None:
    conn = _private()
    subclass = _Text("local_presentation")
    seen = avatar.check_runtime_avatar(claim=subclass)
    assert seen["claim"] == "local_presentation"
    assert type(seen["claim"]) is not str
    assert seen["accepted"] is True
    _refuses(conn, "history_rewrite", claim=subclass)
    assert _tables(conn) == []


def test_each_accepted_subclass_is_history_rewrite() -> None:
    conn = _private()
    for claim in CLAIMS:
        subclass = _Text(claim)
        seen = avatar.check_runtime_avatar(claim=subclass)
        assert seen["claim"] == claim
        assert type(seen["claim"]) is not str
        _refuses(conn, "history_rewrite", claim=subclass)
    assert _tables(conn) == []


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
    assert _rows(conn) == [LOCAL]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_avatar = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_avatar_writes_nothing() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_avatar = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [LOCAL]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_avatar"
        return result

    live.check_runtime_avatar = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["kind"] == "runtime_avatar"
    assert created["claim"] == "local_presentation"
    assert again["claim"] == "local_presentation"
    assert _rows(conn) == [LOCAL]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_avatar

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_avatar = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_avatar = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_avatar_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_avatar")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_avatar = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [LOCAL]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_avatar)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_avatar = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["stored"] is False
    assert created["claim"] == "local_presentation"
    assert _rows(conn) == [LOCAL]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_avatar = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_avatar = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["stored"] == 0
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


def test_a_missing_claim_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("claim", None)

    _swap(conn, missing)


def test_an_empty_claim_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["claim"] = ""

    _swap(conn, empty)


def test_a_claim_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["claim"] = 1

    _swap(conn, other)


def test_a_returned_claim_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["claim"] = _Text("local_presentation")

    _swap(conn, named)


def test_a_returned_claim_outside_the_five_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["claim"] = "paused"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "avatar-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("avatar-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_avatar = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["claim"] == "local_presentation"
    assert _rows(conn) == [LOCAL]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_avatar
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "avatar-secret"
        result["note"] = "avatar-unstored"
        return result

    live.check_runtime_avatar = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_avatar = original
    assert created["claim"] == "local_presentation"
    assert created["secret"] == "avatar-secret"
    assert _rows(conn) == [LOCAL]
    dumped = _dump(conn)
    assert "avatar-secret" not in dumped
    assert "avatar-unstored" not in dumped
    assert "local_presentation" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_avatar (
            kind, claim, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, LOCAL)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_avatar", "local_presentation", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_avatar", "local_presentation", 1, 0))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_avatar
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "avatar-secret"
        return result

    live.check_runtime_avatar = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_avatar = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOCAL]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_avatar SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_avatar")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LOCAL]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_avatar(  # type: ignore[call-arg]
            conn,
            **_fields(body="avatar-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_avatar(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_avatar(  # type: ignore[misc]
            conn,
            "local_presentation",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_avatar(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
