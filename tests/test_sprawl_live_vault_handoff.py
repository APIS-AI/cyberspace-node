"""A vault handoff is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_vault_handoff as handoff_check  # noqa: E402
import sprawl_live_vault_handoff as live  # noqa: E402


COLUMNS = [
    "kind",
    "owner_id",
    "vault_id",
    "world_id",
    "delegated",
    "ownership_stays",
    "home_stays",
    "readable",
]

ROW = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    "world-1",
    "possession",
    1,
    1,
    1,
)
BLANK_OWNER = (
    "vault_handoff",
    " ",
    "vault-1",
    "world-1",
    "possession",
    1,
    1,
    1,
)
BLANK_VAULT = (
    "vault_handoff",
    "owner-1",
    " ",
    "world-1",
    "possession",
    1,
    1,
    1,
)
BLANK_WORLD = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    " ",
    "possession",
    1,
    1,
    1,
)
CONTROL = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    "world-1",
    "control",
    1,
    1,
    1,
)
CUSTODY = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    "world-1",
    "custody",
    1,
    1,
    1,
)
PAYLOAD = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    "world-1",
    "payload_access",
    1,
    1,
    1,
)
OTHER_WORLD = (
    "vault_handoff",
    "owner-1",
    "vault-1",
    "world-2",
    "possession",
    1,
    1,
    1,
)
OTHER_VAULT = (
    "vault_handoff",
    "owner-1",
    "vault-2",
    "world-1",
    "possession",
    1,
    1,
    1,
)
OTHER_OWNER = (
    "vault_handoff",
    "owner-2",
    "vault-1",
    "world-1",
    "possession",
    1,
    1,
    1,
)
FAR = (
    "vault_handoff",
    "owner-3",
    "vault-3",
    "world-3",
    "possession",
    1,
    1,
    1,
)
STORED = [
    BLANK_OWNER,
    BLANK_VAULT,
    BLANK_WORLD,
    CONTROL,
    CUSTODY,
    PAYLOAD,
    ROW,
    OTHER_WORLD,
    OTHER_VAULT,
    OTHER_OWNER,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "owner_id": "owner-1",
        "vault_id": "vault-1",
        "world_id": "world-1",
        "delegated": "possession",
        "session_ended": False,
        "local_state_kept": False,
        "ownership_moves": False,
        "home_moves": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-handoff-")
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
    return live.store_vault_handoff(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, owner_id, vault_id, world_id, delegated,
                   ownership_stays, home_stays, readable
            FROM live_vault_handoff
            ORDER BY owner_id, vault_id, world_id, delegated
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except handoff_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    owner_id: str = "owner-1",
    vault_id: str = "vault-1",
    world_id: str = "world-1",
    delegated: str = "possession",
) -> None:
    assert result == {
        "kind": "vault_handoff",
        "readable": True,
        "stored": False,
        "ownership_stays": True,
        "home_stays": True,
        "owner_id": owner_id,
        "vault_id": vault_id,
        "world_id": world_id,
        "delegated": delegated,
    }
    assert "ownership_moves" not in result
    assert "home_moves" not in result
    assert "session_ended" not in result
    assert "local_state_kept" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "handoff-secret" not in rendered
    assert "handoff-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "handoff-secret" not in dumped
    assert "handoff-unstored" not in dumped
    assert "ownership_moves" not in dumped
    assert "ownership_move" not in dumped
    assert "home_moves" not in dumped
    assert "home_move" not in dumped
    assert "session_ended" not in dumped
    assert "local_state_kept" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(
        conn,
        "bad_owner",
        owner_id="",
        vault_id="",
        ownership_moves=1,
    )
    _refuses(conn, "bad_owner", owner_id=None)
    _refuses(conn, "bad_owner", owner_id=1)
    _refuses(conn, "bad_owner", owner_id=b"owner-1")
    _refuses(conn, "bad_vault", vault_id="")
    _refuses(conn, "bad_vault", vault_id=None)
    _refuses(conn, "bad_vault", vault_id=1)
    _refuses(conn, "bad_vault", vault_id=b"vault-1")
    _refuses(conn, "bad_world", world_id="")
    _refuses(conn, "bad_world", world_id=None)
    _refuses(conn, "bad_world", world_id=1)
    _refuses(conn, "bad_world", world_id=b"world-1")
    _refuses(conn, "bad_delegation", delegated="")
    _refuses(conn, "bad_delegation", delegated=None)
    _refuses(conn, "bad_delegation", delegated=1)
    _refuses(conn, "bad_delegation", delegated="ownership")
    _refuses(conn, "bad_delegation", delegated="Possession")
    _refuses(conn, "bad_delegation", delegated=" ")
    _refuses(conn, "bad_delegation", delegated="", ownership_moves=True)
    _refuses(conn, "dishonest_claim", ownership_moves=1)
    _refuses(conn, "dishonest_claim", ownership_moves="handoff-secret")
    _refuses(conn, "dishonest_claim", ownership_moves=None)
    _refuses(conn, "dishonest_claim", home_moves="handoff-unstored")
    _refuses(conn, "dishonest_claim", home_moves=0)
    _refuses(conn, "dishonest_claim", session_ended=None)
    _refuses(conn, "dishonest_claim", session_ended=1)
    _refuses(conn, "dishonest_claim", local_state_kept="yes")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "ownership_move",
        ownership_moves=True,
        home_moves=True,
    )
    _refuses(
        conn,
        "ownership_move",
        delegated="custody",
        ownership_moves=True,
    )
    _refuses(conn, "home_move", home_moves=True, holds_sol=True)
    _refuses(
        conn,
        "local_state_kept",
        session_ended=True,
        local_state_kept=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank_owner = _store(conn, owner_id=" ")
    _quiet(blank_owner, " ")
    blank_vault = _store(conn, vault_id=" ")
    _quiet(blank_vault, vault_id=" ")
    blank_world = _store(conn, world_id=" ")
    _quiet(blank_world, world_id=" ")
    control = _store(conn, delegated="control")
    _quiet(control, delegated="control")
    custody = _store(conn, delegated="custody")
    _quiet(custody, delegated="custody")
    payload = _store(conn, delegated="payload_access")
    _quiet(payload, delegated="payload_access")
    other_world = _store(conn, world_id="world-2")
    _quiet(other_world, world_id="world-2")
    other_vault = _store(conn, vault_id="vault-2")
    _quiet(other_vault, vault_id="vault-2")
    other_owner = _store(conn, owner_id="owner-2")
    _quiet(other_owner, "owner-2")
    far = _store(conn, owner_id="owner-3", vault_id="vault-3", world_id="world-3")
    _quiet(far, "owner-3", "vault-3", "world-3")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_handoff"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_handoff)")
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
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "rewrite" not in lowered
        assert "sale" not in lowered
        assert "role" not in lowered
        assert "path" not in lowered
        assert "move" not in lowered
        assert "state" not in lowered
        assert "ended" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        ownership_moves=False,
        home_moves=False,
        session_ended=False,
        local_state_kept=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    ended = _store(conn, session_ended=True, local_state_kept=False)
    _quiet(ended)
    kept = _store(conn, session_ended=False, local_state_kept=True)
    _quiet(kept)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        owner_id="owner-3",
        vault_id="vault-3",
        world_id="world-3",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "owner-3", "vault-3", "world-3")
    blank_owner_again = _store(conn, owner_id=" ", ownership_moves=False)
    _quiet(blank_owner_again, " ")
    blank_vault_again = _store(conn, vault_id=" ", home_moves=False)
    _quiet(blank_vault_again, vault_id=" ")
    blank_world_again = _store(conn, world_id=" ", session_ended=True)
    _quiet(blank_world_again, world_id=" ")
    custody_again = _store(conn, delegated="custody", local_state_kept=True)
    _quiet(custody_again, delegated="custody")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_handoff" in dumped
    assert "vault_handoff" in dumped
    assert "owner-1" in dumped
    assert "owner-2" in dumped
    assert "owner-3" in dumped
    assert "vault-1" in dumped
    assert "vault-2" in dumped
    assert "vault-3" in dumped
    assert "world-1" in dumped
    assert "world-2" in dumped
    assert "world-3" in dumped
    assert "possession" in dumped
    assert "custody" in dumped
    assert "control" in dumped
    assert "payload_access" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_owner", owner_id="")
    _refuses(conn, "bad_vault", vault_id="")
    _refuses(conn, "bad_world", world_id="")
    _refuses(conn, "bad_delegation", delegated="ownership")
    _refuses(conn, "ownership_move", ownership_moves=True)
    _refuses(conn, "home_move", home_moves=True)
    _refuses(
        conn,
        "local_state_kept",
        session_ended=True,
        local_state_kept=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", ownership_moves="handoff-secret")
    _refuses(conn, "dishonest_claim", home_moves="handoff-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_vault_handoff"
    ).fetchone()[0]
    assert count == 0
    assert "handoff-secret" not in before
    assert "handoff-unstored" not in before


def test_a_result_that_is_not_a_handoff_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "handoff"
        return result

    live.check_vault_handoff = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert created["kind"] == "handoff"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_handoff = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_handoff = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_handoff = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_handoff = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_handoff = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_handoff = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_handoff = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_handoff

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_handoff = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_handoff = original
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


def test_a_missing_owner_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["owner_id"]

    _swap(conn, missing)


def test_an_empty_owner_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["owner_id"] = ""

    _swap(conn, empty)


def test_an_owner_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("owner-1",), b"owner-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["owner_id"] = value

        _swap(conn, noisy)


def test_a_missing_owner_before_a_false_ownership_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["owner_id"]
        result["ownership_stays"] = False

    _swap(conn, missing)


def test_a_missing_vault_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["vault_id"]

    _swap(conn, missing)


def test_an_empty_vault_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["vault_id"] = ""

    _swap(conn, empty)


def test_a_vault_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("vault-1",), b"vault-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["vault_id"] = value

        _swap(conn, noisy)


def test_a_missing_world_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["world_id"]

    _swap(conn, missing)


def test_an_empty_world_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["world_id"] = ""

    _swap(conn, empty)


def test_a_world_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("world-1",), b"world-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["world_id"] = value

        _swap(conn, noisy)


def test_a_missing_delegation_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delegated"]

    _swap(conn, missing)


def test_an_empty_delegation_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["delegated"] = ""

    _swap(conn, empty)


def test_a_delegation_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("possession",), b"possession"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["delegated"] = value

        _swap(conn, noisy)


def test_a_delegation_that_is_not_cataloged_is_history_rewrite() -> None:
    for bad in ("ownership", "Possession", "payload", "vault", " "):
        conn = _private()

        def named(result: dict[str, object], value: str = bad) -> None:
            result["delegated"] = value

        _swap(conn, named)


def test_a_missing_ownership_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ownership_stays"]

    _swap(conn, missing)


def test_a_false_ownership_bit_is_history_rewrite() -> None:
    conn = _private()

    def moved(result: dict[str, object]) -> None:
        result["ownership_stays"] = False

    _swap(conn, moved)


def test_an_ownership_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["ownership_stays"] = value

        _swap(conn, noisy)


def test_a_missing_home_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["home_stays"]

    _swap(conn, missing)


def test_a_false_home_bit_is_history_rewrite() -> None:
    conn = _private()

    def moved(result: dict[str, object]) -> None:
        result["home_stays"] = False

    _swap(conn, moved)


def test_a_home_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["home_stays"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "ownership_moves",
        "home_moves",
        "session_ended",
        "local_state_kept",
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
        result["ownership_moves"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_handoff (
            kind, owner_id, vault_id, world_id, delegated,
            ownership_stays, home_stays, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        ownership_moves=False,
        home_moves=False,
        session_ended=False,
        local_state_kept=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    ended = _store(conn, session_ended=True, local_state_kept=False)
    _quiet(ended)
    kept = _store(conn, session_ended=False, local_state_kept=True)
    _quiet(kept)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "handoff-secret" not in before
    assert "handoff-unstored" not in before


def test_a_different_ownership_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_handoff",
        "owner-1",
        "vault-1",
        "world-1",
        "possession",
        0,
        1,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_home_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_handoff",
        "owner-1",
        "vault-1",
        "world-1",
        "possession",
        1,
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_handoff",
        "owner-1",
        "vault-1",
        "world-1",
        "possession",
        1,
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


def test_a_whitespace_owner_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, owner_id=" ")
    _quiet(created, " ")
    again = _store(conn, owner_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_OWNER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_vault_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, vault_id=" ")
    _quiet(created, vault_id=" ")
    again = _store(conn, vault_id=" ", home_moves=False)
    _quiet(again, vault_id=" ")
    assert _rows(conn) == [BLANK_VAULT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_world_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, world_id=" ")
    _quiet(created, world_id=" ")
    again = _store(conn, world_id=" ", session_ended=False)
    _quiet(again, world_id=" ")
    assert _rows(conn) == [BLANK_WORLD, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_delegation_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, delegated="custody")
    _quiet(created, delegated="custody")
    again = _store(conn, delegated="custody", ownership_moves=False)
    _quiet(again, delegated="custody")
    assert _rows(conn) == [CUSTODY, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_world_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, world_id="world-2")
    _quiet(created, world_id="world-2")
    again = _store(conn, world_id="world-2", local_state_kept=False)
    _quiet(again, world_id="world-2")
    assert _rows(conn) == [ROW, OTHER_WORLD]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_vault_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, vault_id="vault-2")
    _quiet(created, vault_id="vault-2")
    again = _store(conn, vault_id="vault-2", holds_sol=False)
    _quiet(again, vault_id="vault-2")
    assert _rows(conn) == [ROW, OTHER_VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_owner_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, owner_id="owner-2")
    _quiet(created, "owner-2")
    again = _store(conn, owner_id="owner-2", home_moves=False)
    _quiet(again, "owner-2")
    assert _rows(conn) == [ROW, OTHER_OWNER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_owner_is_the_row() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_id"] = "owner-2"
        return result

    live.check_vault_handoff = marked
    try:
        seen = _store(conn)
        _quiet(seen, "owner-2")
    finally:
        live.check_vault_handoff = original
    assert _rows(conn) == [OTHER_OWNER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_vault_is_the_row() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["vault_id"] = "vault-2"
        return result

    live.check_vault_handoff = marked
    try:
        seen = _store(conn)
        _quiet(seen, vault_id="vault-2")
    finally:
        live.check_vault_handoff = original
    assert _rows(conn) == [OTHER_VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_world_is_the_row() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["world_id"] = "world-2"
        return result

    live.check_vault_handoff = marked
    try:
        seen = _store(conn)
        _quiet(seen, world_id="world-2")
    finally:
        live.check_vault_handoff = original
    assert _rows(conn) == [OTHER_WORLD]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_delegation_is_the_row() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["delegated"] = "custody"
        return result

    live.check_vault_handoff = marked
    try:
        seen = _store(conn)
        _quiet(seen, delegated="custody")
    finally:
        live.check_vault_handoff = original
    assert _rows(conn) == [CUSTODY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_handoff
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "handoff-secret"
        result["note"] = "handoff-unstored"
        result["ownership_moves"] = False
        result["home_moves"] = False
        result["session_ended"] = False
        result["local_state_kept"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_handoff = leaked
    try:
        created = _store(conn)
        other = _store(conn, owner_id="owner-2")
    finally:
        live.check_vault_handoff = original
    assert created["kind"] == "vault_handoff"
    assert created["owner_id"] == "owner-1"
    assert created["vault_id"] == "vault-1"
    assert created["world_id"] == "world-1"
    assert created["delegated"] == "possession"
    assert created["ownership_stays"] is True
    assert created["home_stays"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["owner_id"] == "owner-2"
    assert other["ownership_stays"] is True
    assert other["home_stays"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER_OWNER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_handoff" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_handoff SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_handoff")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(  # type: ignore[call-arg]
            conn,
            owner_id="owner-1",
            vault_id="vault-1",
            world_id="world-1",
            body="handoff-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_owner_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(  # type: ignore[call-arg]
            conn,
            vault_id="vault-1",
            world_id="world-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("owner")
    assert _tables(conn) == []


def test_a_missing_vault_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(  # type: ignore[call-arg]
            conn,
            owner_id="owner-1",
            world_id="world-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("vault")
    assert _tables(conn) == []


def test_a_missing_world_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(  # type: ignore[call-arg]
            conn,
            owner_id="owner-1",
            vault_id="vault-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("world")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(  # type: ignore[misc]
            conn,
            "owner-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_handoff(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
