"""A local frame is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_local_frame as live  # noqa: E402
import sprawl_local_frame as frame_check  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "subject",
    "meters",
    "renderer",
    "readable",
]

SUBJECTS = (
    "avatar",
    "boundary_attachment",
    "object",
    "portal_anchor",
    "portal_shape",
    "room_bounds",
)


def _row(subject_id: str, subject: str) -> tuple[object, ...]:
    return (
        "local_frame",
        subject_id,
        subject,
        1,
        0,
        1,
    )


ROW = _row("subject-1", "avatar")
BLANK = _row(" ", "avatar")
OTHER = _row("subject-2", "avatar")
STORED = (
    [BLANK]
    + [_row("subject-1", subject) for subject in SUBJECTS]
    + [OTHER]
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "subject": "avatar",
        "frame": "local",
        "unit": "meter",
        "global_for_local": False,
        "renderer_owned": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-local-frame-")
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
    return live.store_local_frame(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, subject, meters, renderer, readable
            FROM live_local_frame
            ORDER BY subject_id, subject
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except frame_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "subject-1",
    subject: str = "avatar",
) -> None:
    assert result == {
        "kind": "local_frame",
        "readable": True,
        "stored": False,
        "meters": True,
        "renderer": False,
        "subject_id": subject_id,
        "subject": subject,
    }
    assert "frame" not in result
    assert "unit" not in result
    assert "global_for_local" not in result
    assert "renderer_owned" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "frame-secret" not in rendered
    assert "frame-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "frame-secret" not in dumped
    assert "frame-unstored" not in dumped
    assert "global_for_local" not in dumped
    assert "renderer_owned" not in dumped
    assert "bad_frame" not in dumped
    assert "bad_unit" not in dumped
    assert "bad_subject_id" not in dumped
    assert "bad_subject" not in dumped
    assert "camera" not in dumped
    assert "foot" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_subject_id", subject_id="")
    _refuses(conn, "bad_subject_id", subject_id=None)
    _refuses(conn, "bad_subject_id", subject_id=1)
    _refuses(conn, "bad_subject_id", subject_id=b"subject-1")
    _refuses(conn, "bad_subject", subject="")
    _refuses(conn, "bad_subject", subject=None)
    _refuses(conn, "bad_subject", subject=1)
    _refuses(conn, "bad_subject", subject=b"avatar")
    _refuses(conn, "bad_subject", subject="camera")
    _refuses(conn, "bad_frame", frame="")
    _refuses(conn, "bad_frame", frame=None)
    _refuses(conn, "bad_frame", frame=1)
    _refuses(conn, "bad_frame", frame="global")
    _refuses(conn, "bad_unit", unit="")
    _refuses(conn, "bad_unit", unit=None)
    _refuses(conn, "bad_unit", unit=1)
    _refuses(conn, "bad_unit", unit="foot")
    _refuses(conn, "global_for_local", global_for_local=True)
    _refuses(conn, "renderer_owned", renderer_owned=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", global_for_local=1)
    _refuses(conn, "dishonest_claim", global_for_local="frame-secret")
    _refuses(conn, "dishonest_claim", global_for_local=None)
    _refuses(conn, "dishonest_claim", renderer_owned=1)
    _refuses(conn, "dishonest_claim", renderer_owned="frame-unstored")
    _refuses(conn, "dishonest_claim", renderer_owned=None)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="frame-secret")
    _refuses(conn, "dishonest_claim", routes_sol="false")
    _refuses(conn, "bad_subject_id", subject_id="", subject="camera")
    _refuses(conn, "bad_subject", subject="camera", frame="global")
    _refuses(conn, "bad_frame", frame="global", unit="foot")
    _refuses(conn, "bad_unit", unit="foot", global_for_local=True)
    _refuses(conn, "global_for_local", global_for_local=True, holds_sol=True)
    _refuses(conn, "renderer_owned", renderer_owned=True, holds_sol=True)
    _refuses(conn, "dishonest_claim", global_for_local=1, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, subject_id=" ")
    _quiet(blank, " ")
    for subject in SUBJECTS:
        if subject == "avatar":
            continue
        seen = _store(conn, subject=subject)
        _quiet(seen, "subject-1", subject)
    other = _store(conn, subject_id="subject-2", subject="avatar")
    _quiet(other, "subject-2", "avatar")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_local_frame"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_local_frame)")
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
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "canonical" not in lowered
        assert "world" not in lowered
        assert "merchant" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "home" not in lowered
        assert "route" not in lowered
        assert "frame" not in lowered
        assert "unit" not in lowered
        assert "global" not in lowered
        assert "owned" not in lowered
        assert "foot" not in lowered
        assert "camera" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        frame="local",
        unit="meter",
        global_for_local=False,
        renderer_owned=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_local_frame(
        conn,
        subject_id="subject-1",
        subject="avatar",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    blank_again = _store(conn, subject_id=" ", frame="local", unit="meter")
    _quiet(blank_again, " ")
    for subject in SUBJECTS:
        if subject == "avatar":
            continue
        repeated = _store(
            conn,
            subject=subject,
            global_for_local=False,
            renderer_owned=False,
        )
        _quiet(repeated, "subject-1", subject)
    other_again = _store(
        conn,
        subject_id="subject-2",
        subject="avatar",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(other_again, "subject-2", "avatar")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_local_frame" in dumped
    assert "local_frame" in dumped
    assert "subject-1" in dumped
    assert "subject-2" in dumped
    for subject in SUBJECTS:
        assert subject in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_subject_id", subject_id="")
    _refuses(conn, "bad_subject", subject="camera")
    _refuses(conn, "bad_frame", frame="global")
    _refuses(conn, "bad_unit", unit="foot")
    _refuses(conn, "global_for_local", global_for_local=True)
    _refuses(conn, "renderer_owned", renderer_owned=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", global_for_local="frame-secret")
    _refuses(conn, "dishonest_claim", renderer_owned=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_local_frame").fetchone()[0]
    assert count == 0
    assert "frame-secret" not in before
    assert "frame-unstored" not in before


def test_a_result_that_is_not_a_frame_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "node_footprint"
        return result

    live.check_local_frame = other
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert created["kind"] == "node_footprint"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_local_frame = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_local_frame = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_local_frame = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_local_frame = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_local_frame = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_frame
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_local_frame = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_frame = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_local_frame

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_local_frame = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_frame = original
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


def test_a_missing_subject_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]

    _swap(conn, missing)


def test_an_empty_subject_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject_id"] = ""

    _swap(conn, empty)


def test_a_subject_id_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("subject-1",), b"subject-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def camera(result: dict[str, object]) -> None:
        result["subject"] = "camera"

    _swap(conn, camera)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("avatar",), b"avatar"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject"] = value

        _swap(conn, noisy)


def test_a_missing_meters_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["meters"]

    _swap(conn, missing)


def test_a_false_meters_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["meters"] = False

    _swap(conn, closed)


def test_a_meters_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["meters"] = value

        _swap(conn, noisy)


def test_a_missing_renderer_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["renderer"]

    _swap(conn, missing)


def test_a_true_renderer_bit_is_history_rewrite() -> None:
    conn = _private()

    def owned(result: dict[str, object]) -> None:
        result["renderer"] = True

    _swap(conn, owned)


def test_a_renderer_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["renderer"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "global_for_local",
        "renderer_owned",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_frame_that_is_not_local_is_history_rewrite() -> None:
    for bad in ("global", "", None, 1, True):
        conn = _private()

        def closed(result: dict[str, object], value: object = bad) -> None:
            result["frame"] = value

        _swap(conn, closed)


def test_a_unit_that_is_not_a_meter_is_history_rewrite() -> None:
    for bad in ("foot", "", None, 1, False):
        conn = _private()

        def closed(result: dict[str, object], value: object = bad) -> None:
            result["unit"] = value

        _swap(conn, closed)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["global_for_local"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_frame (
            kind, subject_id, subject, meters, renderer, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
    omitted = live.store_local_frame(
        conn,
        subject_id="subject-1",
        subject="avatar",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        frame="local",
        unit="meter",
        global_for_local=False,
        renderer_owned=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "frame-secret" not in before
    assert "frame-unstored" not in before


def test_a_different_meters_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "local_frame",
        "subject-1",
        "avatar",
        0,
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


def test_a_different_renderer_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "local_frame",
        "subject-1",
        "avatar",
        1,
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "local_frame",
        "subject-1",
        "avatar",
        1,
        0,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_subject_id_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", frame="local", unit="meter")
    _quiet(again, " ")
    assert _rows(conn) == [BLANK, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject="room_bounds", global_for_local=False)
    _quiet(created, "subject-1", "room_bounds")
    again = _store(conn, subject="room_bounds", renderer_owned=False)
    _quiet(again, "subject-1", "room_bounds")
    assert _rows(conn) == [ROW, _row("subject-1", "room_bounds")]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_id_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id="subject-2", holds_sol=False)
    _quiet(created, "subject-2")
    again = _store(conn, subject_id="subject-2", routes_sol=False)
    _quiet(again, "subject-2")
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_an_allowed_frame_and_unit_stay_off_the_row() -> None:
    original = live.check_local_frame
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["frame"] = "local"
        result["unit"] = "meter"
        return result

    live.check_local_frame = marked
    try:
        seen = _store(conn)
    finally:
        live.check_local_frame = original
    assert seen["frame"] == "local"
    assert seen["unit"] == "meter"
    assert seen["meters"] is True
    assert seen["renderer"] is False
    assert seen["stored"] is False
    assert _rows(conn) == [ROW]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_local_frame)")
    ]
    assert "frame" not in names
    assert "unit" not in names
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_id_is_the_row() -> None:
    original = live.check_local_frame
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_local_frame = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-2")
    finally:
        live.check_local_frame = original
    assert _rows(conn) == [OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_local_frame
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject"] = "object"
        return result

    live.check_local_frame = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-1", "object")
    finally:
        live.check_local_frame = original
    assert _rows(conn) == [_row("subject-1", "object")]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_local_frame
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "frame-secret"
        result["note"] = "frame-unstored"
        result["frame"] = "local"
        result["unit"] = "meter"
        result["global_for_local"] = False
        result["renderer_owned"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_local_frame = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="subject-2", subject="portal_anchor")
    finally:
        live.check_local_frame = original
    assert created["kind"] == "local_frame"
    assert created["subject_id"] == "subject-1"
    assert created["subject"] == "avatar"
    assert created["meters"] is True
    assert created["renderer"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-2"
    assert other["subject"] == "portal_anchor"
    assert other["meters"] is True
    assert other["renderer"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ROW,
        _row("subject-2", "portal_anchor"),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "local_frame" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_local_frame SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_local_frame")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_local_frame(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            subject="avatar",
            body="frame-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_id_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_frame(  # type: ignore[call-arg]
            conn,
            subject="avatar",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject_id")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_frame(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_frame(  # type: ignore[misc]
            conn,
            "subject-1",
            "avatar",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_frame(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
