"""A feature-manifest claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_feature_manifest as manifest_check  # noqa: E402
import sprawl_live_feature_manifest as live  # noqa: E402


COLUMNS = [
    "kind",
    "delivers",
    "installed",
    "readable",
]

_PERMITTED = ("room_messages", "voice_chat")

_FIELDS = {
    "permitted_channels": _PERMITTED,
    "subscribed_channels": ("room_messages",),
    "auto_install": False,
    "subscribe_all": False,
    "unauthorized_surface": False,
    "explicit": True,
    "additive": True,
    "revocable": True,
    "minimal": True,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _encoded(channels: tuple[str, ...]) -> str:
    return "".join(f"{len(name)}:{name}" for name in channels)


def _row(channels: tuple[str, ...]) -> tuple[object, ...]:
    return ("feature_manifest", _encoded(channels), 0, 1)


ACCEPTED = _row(("room_messages",))


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-feature-manifest-")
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
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_feature_manifest(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, delivers, installed, readable
            FROM live_feature_manifest
            ORDER BY delivers
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except manifest_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    channels: tuple[str, ...] = ("room_messages",),
) -> None:
    assert result == {
        "kind": "feature_manifest",
        "readable": True,
        "stored": False,
        "installed": False,
        "delivers": channels,
    }
    assert "permitted_channels" not in result
    assert "subscribed_channels" not in result
    assert "auto_install" not in result
    assert "subscribe_all" not in result
    assert "unauthorized_surface" not in result
    assert "explicit" not in result
    assert "additive" not in result
    assert "revocable" not in result
    assert "minimal" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "feature-manifest-secret" not in rendered
    assert "voice_chat" not in rendered


def _stays_off(dumped: str) -> None:
    assert "permitted_channels" not in dumped
    assert "subscribed_channels" not in dumped
    assert "auto_install" not in dumped
    assert "subscribe_all" not in dumped
    assert "unauthorized_surface" not in dumped
    assert "explicit" not in dumped
    assert "additive" not in dumped
    assert "revocable" not in dumped
    assert "minimal" not in dumped
    assert "voice_chat" not in dumped
    assert "feature-manifest-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_presence_gate" not in dumped
    assert "participant_positions" not in dumped


def _permit(*channels: str) -> tuple[str, ...]:
    seen: list[str] = []
    for name in ("room_messages", "voice_chat", *channels):
        if name not in seen:
            seen.append(name)
    return tuple(seen)


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "auto_install", auto_install=True)
    _refuses(conn, "subscribe_all", subscribe_all=True)
    _refuses(conn, "unauthorized_surface", unauthorized_surface=True)
    _refuses(
        conn,
        "unauthorized_surface",
        subscribed_channels=("room_messages", "objects"),
    )
    _refuses(conn, "not_explicit", explicit=False)
    _refuses(conn, "not_additive", additive=False)
    _refuses(conn, "not_revocable", revocable=False)
    _refuses(conn, "not_minimal", minimal=False)
    _refuses(conn, "bad_channels", permitted_channels=["room_messages", "voice_chat"])
    _refuses(conn, "bad_channels", subscribed_channels=["room_messages"])
    _refuses(conn, "bad_channels", subscribed_channels=("",))
    _refuses(conn, "bad_channels", permitted_channels=("room_messages", None))
    _refuses(conn, "bad_channels", subscribed_channels="room_messages")
    _refuses(conn, "bad_channels", permitted_channels="room_messages")
    _refuses(conn, "bad_channels", permitted_channels=None)
    _refuses(conn, "bad_channels", subscribed_channels=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", explicit="yes")
    _refuses(conn, "dishonest_claim", auto_install=1)
    _refuses(conn, "dishonest_claim", additive=0)
    _refuses(conn, "dishonest_claim", minimal=None)
    _refuses(conn, "dishonest_claim", subscribe_all="no")
    _refuses(conn, "dishonest_claim", revocable=0)
    _refuses(conn, "dishonest_claim", unauthorized_surface=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_feature_manifest"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_feature_manifest)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "permit" not in lowered
        assert "subscrib" not in lowered
        assert "auto" not in lowered
        assert "explicit" not in lowered
        assert "additive" not in lowered
        assert "revoc" not in lowered
        assert "minimal" not in lowered
        assert "unauthor" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    wider = _store(
        conn,
        permitted_channels=("voice_chat", "room_messages", "artifacts"),
    )
    _quiet(wider)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    deliveries = [
        ("artifacts", "room_messages"),
        ("room_messages", "artifacts"),
        ("room_messages", "room_messages"),
        (),
        ("plugin:forge/render_jobs",),
        (":",),
        ("a", "b"),
        ("a1:b",),
    ]
    for channels in deliveries:
        seen = _store(
            conn,
            permitted_channels=_permit(*channels),
            subscribed_channels=channels,
        )
        _quiet(seen, channels)
        repeat = _store(
            conn,
            permitted_channels=_permit(*channels),
            subscribed_channels=channels,
        )
        _quiet(repeat, channels)
    _refuse_all(conn)
    expected = [ACCEPTED]
    expected.extend(_row(channels) for channels in deliveries)
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_feature_manifest" in dumped
    assert "feature_manifest" in dumped
    assert "room_messages" in dumped
    assert "plugin:forge/render_jobs" in dumped
    assert _encoded(("a1:b",)) in dumped
    assert _encoded(("a", "b")) in dumped
    assert _encoded((":",)) in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "auto_install", auto_install=True)
    _refuses(conn, "subscribe_all", subscribe_all=True)
    _refuses(conn, "unauthorized_surface", unauthorized_surface=True)
    _refuses(conn, "not_explicit", explicit=False)
    _refuses(conn, "not_additive", additive=False)
    _refuses(conn, "not_revocable", revocable=False)
    _refuses(conn, "not_minimal", minimal=False)
    _refuses(conn, "bad_channels", subscribed_channels=["room_messages"])
    _refuses(conn, "dishonest_claim", explicit="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_feature_manifest"
    ).fetchone()[0]
    assert count == 0
    assert "room_messages" not in before
    assert "voice_chat" not in before
    assert "feature-manifest-secret" not in before


def test_a_result_that_is_not_a_feature_manifest_writes_nothing() -> None:
    original = live.check_feature_manifest
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "manifest"
        return result

    live.check_feature_manifest = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_feature_manifest = original
    assert created["kind"] == "manifest"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_feature_manifest

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_feature_manifest = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_feature_manifest = original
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


def test_an_installed_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def installed(result: dict[str, object]) -> None:
        result["installed"] = True

    _swap(conn, installed)


def test_a_missing_installed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["installed"]

    _swap(conn, missing)


def test_an_installed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["installed"] = 0

    _swap(conn, noisy)


def test_a_missing_delivery_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delivers"]

    _swap(conn, missing)


def test_a_delivery_list_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["delivers"] = ["room_messages"]

    _swap(conn, listed)


def test_a_delivery_string_is_history_rewrite() -> None:
    conn = _private()

    def text(result: dict[str, object]) -> None:
        result["delivers"] = "room_messages"

    _swap(conn, text)


def test_an_empty_delivered_name_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["delivers"] = ("",)

    _swap(conn, empty)


def test_a_non_string_delivered_name_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["delivers"] = ("room_messages", None)

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_feature_manifest
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_feature_manifest = noisy
    try:
        created = _store(conn)
    finally:
        live.check_feature_manifest = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_feature_manifest
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_feature_manifest = noisy
    try:
        created = _store(conn)
    finally:
        live.check_feature_manifest = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("permitted_channels", ("room_messages", "voice_chat")),
        ("subscribed_channels", ("room_messages",)),
        ("auto_install", True),
        ("subscribe_all", True),
        ("unauthorized_surface", True),
        ("explicit", True),
        ("additive", True),
        ("revocable", True),
        ("minimal", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["auto_install"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_feature_manifest (
            kind, delivers, installed, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ACCEPTED)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    wider = _store(
        conn,
        permitted_channels=("voice_chat", "room_messages", "artifacts"),
    )
    _quiet(wider)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_installed_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("feature_manifest", _encoded(("room_messages",)), 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("feature_manifest", _encoded(("room_messages",)), 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_delivery_is_another_row() -> None:
    conn = _private()
    planted = ("feature_manifest", "4:kept", 0, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [ACCEPTED, planted]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "4:kept" in dumped
    assert "voice_chat" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_feature_manifest
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "feature-manifest-secret"
        result["note"] = "voice_chat"
        result["permitted_channels"] = False
        result["subscribed_channels"] = False
        result["auto_install"] = False
        result["subscribe_all"] = False
        result["unauthorized_surface"] = False
        result["explicit"] = False
        result["additive"] = False
        result["revocable"] = False
        result["minimal"] = False
        result["holds_sol"] = False
        return result

    live.check_feature_manifest = leaked
    try:
        created = _store(conn)
        empty = _store(conn, subscribed_channels=())
    finally:
        live.check_feature_manifest = original
    assert created["kind"] == "feature_manifest"
    assert created["installed"] is False
    assert created["delivers"] == ("room_messages",)
    assert created["readable"] is True
    assert created["stored"] is False
    assert empty["delivers"] == ()
    assert empty["stored"] is False
    assert _rows(conn) == [_row(()), ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "feature_manifest" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_feature_manifest SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_feature_manifest")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_feature_manifest(  # type: ignore[misc]
            conn,
            ("room_messages",),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_feature_manifest(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
