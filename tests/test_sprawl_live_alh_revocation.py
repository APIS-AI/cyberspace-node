"""An ALH revocation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_revocation as revocation_check  # noqa: E402
import sprawl_live_alh_revocation as live  # noqa: E402


class _SubjectName(str):
    pass


class _ScopeName(str):
    pass


class _TimingName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "subject_id",
    "scope",
    "timing",
    "explicit",
    "readable",
]

SCOPES = (
    "backend",
    "creator_key",
    "manifest",
    "portable_logic",
    "version_line",
)
TIMINGS = (
    "advisory",
    "hard_fail",
    "next_load",
    "next_refresh",
)

PAIR = (
    "alh_revocation",
    "artifact-1",
    "backend",
    "hard_fail",
    1,
    1,
)
BLANK = (
    "alh_revocation",
    " ",
    "backend",
    "hard_fail",
    1,
    1,
)
LEAD = (
    "alh_revocation",
    " artifact-1",
    "backend",
    "hard_fail",
    1,
    1,
)
OTHER = (
    "alh_revocation",
    "artifact-2",
    "backend",
    "hard_fail",
    1,
    1,
)
VERSION = (
    "alh_revocation",
    "artifact-1",
    "version_line",
    "next_load",
    1,
    1,
)
ADVISORY = (
    "alh_revocation",
    "artifact-1",
    "manifest",
    "advisory",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "artifact-1",
        "scope": "backend",
        "timing": "hard_fail",
        "public_network": True,
        "continues_forever": False,
        "kills_family": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-revocation-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _input(**overrides)
    return live.store_alh_revocation(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, scope, timing, explicit, readable
            FROM live_alh_revocation
            ORDER BY subject_id, scope, timing
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except revocation_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "artifact-1",
    scope: str = "backend",
    timing: str = "hard_fail",
) -> None:
    assert result == {
        "kind": "alh_revocation",
        "readable": True,
        "stored": False,
        "explicit": True,
        "scope": scope,
        "timing": timing,
        "subject_id": subject_id,
    }
    assert type(result["subject_id"]) is str
    assert type(result["scope"]) is str
    assert type(result["timing"]) is str
    assert "public_network" not in result
    assert "continues_forever" not in result
    assert "kills_family" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "revocation-secret" not in rendered
    assert "revocation-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "revocation-secret" not in dumped
    assert "revocation-unstored" not in dumped
    assert "public_network" not in dumped
    assert "continues_forever" not in dumped
    assert "kills_family" not in dumped
    assert "advisory_public" not in dumped
    assert "bad_subject" not in dumped
    assert "bad_scope" not in dumped
    assert "bad_timing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=True)
    _refuses(conn, "bad_subject", subject_id=False)
    _refuses(conn, "bad_subject", subject_id=b"artifact-1")
    _refuses(conn, "bad_subject", subject_id=_SubjectName(""))
    _refuses(conn, "bad_scope", scope="wallet")
    _refuses(conn, "bad_scope", scope="")
    _refuses(conn, "bad_scope", scope=None)
    _refuses(conn, "bad_scope", scope=1)
    _refuses(conn, "bad_scope", scope=True)
    _refuses(conn, "bad_scope", scope=False)
    _refuses(conn, "bad_scope", scope=b"backend")
    _refuses(conn, "bad_scope", scope=_ScopeName("wallet"))
    _refuses(conn, "bad_scope", scope="Backend")
    _refuses(conn, "bad_scope", scope=" backend")
    _refuses(conn, "bad_scope", scope="backend ")
    _refuses(conn, "bad_timing", timing="eventually")
    _refuses(conn, "bad_timing", timing="")
    _refuses(conn, "bad_timing", timing=None)
    _refuses(conn, "bad_timing", timing=1)
    _refuses(conn, "bad_timing", timing=True)
    _refuses(conn, "bad_timing", timing=False)
    _refuses(conn, "bad_timing", timing=b"hard_fail")
    _refuses(conn, "bad_timing", timing=_TimingName("eventually"))
    _refuses(conn, "bad_timing", timing="Hard_fail")
    _refuses(conn, "bad_timing", timing=" hard_fail")
    _refuses(conn, "bad_timing", timing="hard_fail ")
    _refuses(conn, "advisory_public", scope="manifest", timing="advisory")
    _refuses(
        conn,
        "advisory_public",
        scope="manifest",
        timing="advisory",
        public_network=True,
    )
    _refuses(conn, "continues", continues_forever=True)
    _refuses(conn, "kills_family", scope="backend", kills_family=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", public_network=1)
    _refuses(conn, "dishonest_claim", public_network=None)
    _refuses(conn, "dishonest_claim", public_network="revocation-secret")
    _refuses(conn, "dishonest_claim", continues_forever=0)
    _refuses(conn, "dishonest_claim", continues_forever="no")
    _refuses(conn, "dishonest_claim", kills_family=1)
    _refuses(conn, "dishonest_claim", kills_family="revocation-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="revocation-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="revocation-secret")
    _refuses(
        conn,
        "advisory_public",
        scope="manifest",
        timing="advisory",
        continues_forever=True,
    )
    _refuses(conn, "continues", continues_forever=True, holds_sol=True)
    _refuses(
        conn,
        "kills_family",
        scope="backend",
        kills_family=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "bad_subject", subject_id="", scope="wallet")
    _refuses(conn, "bad_scope", scope="wallet", holds_sol=True)
    _refuses(conn, "bad_timing", timing="eventually", continues_forever=True)
    _refuses(
        conn,
        "dishonest_claim",
        public_network="revocation-secret",
        continues_forever=True,
    )
    _refuses(conn, "history_rewrite", subject_id=_SubjectName("artifact-1"))
    _refuses(conn, "history_rewrite", scope=_ScopeName("backend"))
    _refuses(conn, "history_rewrite", timing=_TimingName("hard_fail"))


def test_a_claim_records_the_revocation_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_revocation"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_revocation)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "hold" not in lowered
        assert "private" not in lowered
        assert "public" not in lowered
        assert "family" not in lowered
        assert "forever" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        public_network=True,
        continues_forever=False,
        kills_family=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_revocation(
        conn,
        subject_id="artifact-1",
        scope="backend",
        timing="hard_fail",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_public_network_revocation_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, public_network=True)
    _quiet(again)
    assert "public_network" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_private_network_revocation_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, public_network=False)
    _quiet(again)
    assert "public_network" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_family_kill_on_a_version_line_does_not_write_again() -> None:
    conn = _private()
    created = _store(
        conn,
        scope="version_line",
        timing="next_load",
        kills_family=True,
    )
    _quiet(created, scope="version_line", timing="next_load")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        scope="version_line",
        timing="next_load",
        kills_family=True,
        public_network=False,
    )
    _quiet(again, scope="version_line", timing="next_load")
    assert "kills_family" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [VERSION]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        public_network=True,
        continues_forever=False,
        kills_family=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_each_scope_is_its_own_row() -> None:
    conn = _private()
    seen = []
    for scope in SCOPES:
        created = _store(conn, scope=scope, timing="hard_fail")
        _quiet(created, scope=scope, timing="hard_fail")
        seen.append(
            (
                "alh_revocation",
                "artifact-1",
                scope,
                "hard_fail",
                1,
                1,
            )
        )
        again = _store(conn, scope=scope, timing="hard_fail", public_network=False)
        _quiet(again, scope=scope, timing="hard_fail")
    assert _rows(conn) == sorted(seen, key=lambda row: (row[1], row[2], row[3]))
    _stays_off(_dump(conn))


def test_each_timing_is_its_own_row() -> None:
    conn = _private()
    seen = []
    for timing in TIMINGS:
        created = _store(
            conn,
            scope="manifest",
            timing=timing,
            public_network=False,
        )
        _quiet(created, scope="manifest", timing=timing)
        seen.append(
            (
                "alh_revocation",
                "artifact-1",
                "manifest",
                timing,
                1,
                1,
            )
        )
        again = _store(
            conn,
            scope="manifest",
            timing=timing,
            public_network=False,
            kills_family=False,
        )
        _quiet(again, scope="manifest", timing=timing)
    assert _rows(conn) == sorted(seen, key=lambda row: (row[1], row[2], row[3]))
    _stays_off(_dump(conn))


def test_the_subjects_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, subject_id=" ")
    _quiet(blank, subject_id=" ")
    lead = _store(conn, subject_id=" artifact-1")
    _quiet(lead, subject_id=" artifact-1")
    other = _store(conn, subject_id="artifact-2")
    _quiet(other, subject_id="artifact-2")
    again = _store(conn, public_network=False, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, PAIR, OTHER]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_revocation = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_revocation_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_audit"
        return result

    live.check_alh_revocation = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert created["kind"] == "alh_audit"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_revocation = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_revocation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_revocation = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_revocation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_revocation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_revocation = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_revocation = original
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

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("alh_revocation")

    _swap(conn, marked)


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject_id"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("artifact-1",), b"artifact-1", _SubjectName("artifact-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_scope_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["scope"]

    _swap(conn, missing)


def test_a_scope_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["scope"] = "wallet"

    _swap(conn, other)


def test_an_empty_scope_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["scope"] = ""

    _swap(conn, empty)


def test_a_scope_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("backend",), b"backend", _ScopeName("backend")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["scope"] = value

        _swap(conn, noisy)


def test_a_missing_timing_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["timing"]

    _swap(conn, missing)


def test_a_timing_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["timing"] = "eventually"

    _swap(conn, other)


def test_an_empty_timing_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["timing"] = ""

    _swap(conn, empty)


def test_a_timing_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("hard_fail",), b"hard_fail", _TimingName("hard_fail")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["timing"] = value

        _swap(conn, noisy)


def test_a_missing_explicit_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["explicit"]

    _swap(conn, missing)


def test_a_false_explicit_bit_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["explicit"] = False

    _swap(conn, quiet)


def test_an_explicit_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["explicit"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "public_network",
        "continues_forever",
        "kills_family",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["public_network"] = 0

    _swap(conn, noisy)


def test_a_missing_public_network_still_records_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("public_network", None)
        return result

    live.check_alh_revocation = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_revocation = original
    assert "public_network" not in created
    assert created["kind"] == "alh_revocation"
    assert created["subject_id"] == "artifact-1"
    assert created["scope"] == "backend"
    assert created["timing"] == "hard_fail"
    assert created["explicit"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "public_network" not in _dump(conn)


def test_a_missing_family_kill_still_records_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kills_family", None)
        return result

    live.check_alh_revocation = missing
    try:
        created = _store(
            conn,
            scope="version_line",
            timing="next_load",
            kills_family=True,
        )
    finally:
        live.check_alh_revocation = original
    assert "kills_family" not in created
    assert created["scope"] == "version_line"
    assert created["timing"] == "next_load"
    assert created["explicit"] is True
    assert created["stored"] is False
    assert _rows(conn) == [VERSION]
    assert "kills_family" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_revocation (
            kind, subject_id, scope, timing, explicit, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_alh_revocation(
        conn,
        subject_id="artifact-1",
        scope="backend",
        timing="hard_fail",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        public_network=False,
        kills_family=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_explicit_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_revocation",
        "artifact-1",
        "backend",
        "hard_fail",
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
        "alh_revocation",
        "artifact-1",
        "backend",
        "hard_fail",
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id=" ")
    _quiet(created, subject_id=" ")
    again = _store(conn, subject_id=" ", holds_sol=False)
    _quiet(again, subject_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id=" artifact-1")
    _quiet(created, subject_id=" artifact-1")
    again = _store(conn, subject_id=" artifact-1", routes_sol=False)
    _quiet(again, subject_id=" artifact-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id="artifact-2", public_network=True)
    _quiet(created, subject_id="artifact-2")
    again = _store(
        conn,
        subject_id="artifact-2",
        public_network=False,
        routes_sol=False,
    )
    _quiet(again, subject_id="artifact-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_scope_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        scope="version_line",
        timing="next_load",
        kills_family=True,
    )
    _quiet(created, scope="version_line", timing="next_load")
    again = _store(
        conn,
        scope="version_line",
        timing="next_load",
        kills_family=False,
    )
    _quiet(again, scope="version_line", timing="next_load")
    assert _rows(conn) == [PAIR, VERSION]
    _stays_off(_dump(conn))


def test_a_different_timing_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        scope="manifest",
        timing="advisory",
        public_network=False,
    )
    _quiet(created, scope="manifest", timing="advisory")
    again = _store(
        conn,
        scope="manifest",
        timing="advisory",
        public_network=False,
    )
    _quiet(again, scope="manifest", timing="advisory")
    assert _rows(conn) == [PAIR, ADVISORY]
    _stays_off(_dump(conn))


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "artifact-2"
        return result

    live.check_alh_revocation = marked
    try:
        seen = _store(conn)
        _quiet(seen, subject_id="artifact-2")
    finally:
        live.check_alh_revocation = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_returned_scope_is_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["scope"] = "version_line"
        result["timing"] = "next_load"
        return result

    live.check_alh_revocation = marked
    try:
        seen = _store(conn)
        _quiet(seen, scope="version_line", timing="next_load")
    finally:
        live.check_alh_revocation = original
    assert _rows(conn) == [VERSION]
    _stays_off(_dump(conn))


def test_a_returned_timing_is_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["scope"] = "manifest"
        result["timing"] = "advisory"
        return result

    live.check_alh_revocation = marked
    try:
        seen = _store(conn, public_network=False)
        _quiet(seen, scope="manifest", timing="advisory")
    finally:
        live.check_alh_revocation = original
    assert _rows(conn) == [ADVISORY]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_revocation
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "revocation-secret"
        result["note"] = "revocation-unstored"
        result["public_network"] = False
        result["continues_forever"] = False
        result["kills_family"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_revocation = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="artifact-2")
    finally:
        live.check_alh_revocation = original
    assert created["kind"] == "alh_revocation"
    assert created["subject_id"] == "artifact-1"
    assert created["scope"] == "backend"
    assert created["timing"] == "hard_fail"
    assert created["explicit"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "artifact-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_revocation" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_revocation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_revocation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_revocation(  # type: ignore[call-arg]
            conn,
            subject_id="artifact-1",
            scope="backend",
            timing="hard_fail",
            body="revocation-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_revocation(conn, "artifact-1", "backend", "hard_fail")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_revocation(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
