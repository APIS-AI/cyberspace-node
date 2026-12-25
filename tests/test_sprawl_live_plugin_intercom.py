"""A plugin-intercom claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_intercom as live  # noqa: E402
import sprawl_plugin_intercom as intercom_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "peer_plugin_id",
    "surface",
    "kernel",
    "readable",
]

_SURFACES = ("objects", "channels", "messages", "manifests", "controls")

ROW = (
    "plugin_intercom",
    "alpha",
    "beta",
    "objects",
    0,
    1,
)
CHANNELS = (
    "plugin_intercom",
    "alpha",
    "beta",
    "channels",
    0,
    1,
)
MESSAGES = (
    "plugin_intercom",
    "alpha",
    "beta",
    "messages",
    0,
    1,
)
MANIFESTS = (
    "plugin_intercom",
    "alpha",
    "beta",
    "manifests",
    0,
    1,
)
CONTROLS = (
    "plugin_intercom",
    "alpha",
    "beta",
    "controls",
    0,
    1,
)
OTHER = (
    "plugin_intercom",
    "alpha",
    "gamma",
    "objects",
    0,
    1,
)
SWAPPED = (
    "plugin_intercom",
    "beta",
    "alpha",
    "objects",
    0,
    1,
)
STORED = [
    CHANNELS,
    CONTROLS,
    MANIFESTS,
    MESSAGES,
    ROW,
    OTHER,
    SWAPPED,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "alpha",
        "peer_plugin_id": "beta",
        "surface": "objects",
        "reads_sqlite": False,
        "reads_config": False,
        "imports_private": False,
        "private_fs": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-intercom-")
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
    return live.store_plugin_intercom(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, peer_plugin_id, surface, kernel, readable
            FROM live_plugin_intercom
            ORDER BY plugin_id, peer_plugin_id, surface
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except intercom_check.PluginIntercomError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    plugin_id: str = "alpha",
    peer_plugin_id: str = "beta",
    surface: str = "objects",
) -> None:
    assert result == {
        "kind": "plugin_intercom",
        "readable": True,
        "stored": False,
        "kernel": False,
        "surface": surface,
        "plugin_id": plugin_id,
        "peer_plugin_id": peer_plugin_id,
    }
    assert "reads_sqlite" not in result
    assert "reads_config" not in result
    assert "imports_private" not in result
    assert "private_fs" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "intercom-surface-unstored" not in rendered
    assert "intercom-peer-secret" not in rendered
    assert "intercom-sqlite-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "intercom-surface-unstored" not in dumped
    assert "intercom-peer-secret" not in dumped
    assert "intercom-sqlite-secret" not in dumped
    assert "reads_sqlite" not in dumped
    assert "reads_config" not in dumped
    assert "imports_private" not in dumped
    assert "private_fs" not in dumped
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
    _refuses(conn, "bad_peer", plugin_id="alpha", peer_plugin_id="alpha")
    _refuses(conn, "bad_peer", plugin_id="", peer_plugin_id="beta")
    _refuses(conn, "bad_peer", plugin_id="alpha", peer_plugin_id="")
    _refuses(conn, "bad_peer", plugin_id="", peer_plugin_id="")
    _refuses(conn, "bad_peer", plugin_id=None, peer_plugin_id="beta")
    _refuses(conn, "bad_peer", plugin_id="alpha", peer_plugin_id=None)
    _refuses(conn, "bad_peer", plugin_id=1, peer_plugin_id="beta")
    _refuses(conn, "bad_peer", plugin_id="alpha", peer_plugin_id=2)
    _refuses(
        conn,
        "bad_peer",
        plugin_id="intercom-peer-secret",
        peer_plugin_id="intercom-peer-secret",
    )
    _refuses(conn, "bad_peer", plugin_id="", peer_plugin_id="", surface="shared")
    _refuses(conn, "bad_surface", surface="")
    _refuses(conn, "bad_surface", surface=None)
    _refuses(conn, "bad_surface", surface=1)
    _refuses(conn, "bad_surface", surface="intercom-surface-unstored")
    _refuses(conn, "bad_surface", surface="shared")
    _refuses(conn, "bad_surface", surface="kernel")
    _refuses(conn, "bad_surface", surface="pipes")
    _refuses(conn, "bad_surface", surface="OBJECTS")
    _refuses(conn, "bad_surface", surface="controls ")
    for surface in _SURFACES:
        _refuses(conn, "sibling_sqlite", surface=surface, reads_sqlite=True)
        _refuses(conn, "sibling_config", surface=surface, reads_config=True)
        _refuses(
            conn,
            "private_import",
            surface=surface,
            imports_private=True,
        )
        _refuses(conn, "private_fs", surface=surface, private_fs=True)
    _refuses(conn, "dishonest_claim", reads_sqlite=1)
    _refuses(conn, "dishonest_claim", reads_sqlite="intercom-sqlite-secret")
    _refuses(conn, "dishonest_claim", reads_sqlite=None)
    _refuses(conn, "dishonest_claim", reads_config=0)
    _refuses(conn, "dishonest_claim", reads_config="yes")
    _refuses(conn, "dishonest_claim", imports_private=1)
    _refuses(conn, "dishonest_claim", imports_private=None)
    _refuses(conn, "dishonest_claim", private_fs=0)
    _refuses(conn, "dishonest_claim", private_fs=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(
        conn,
        "dishonest_claim",
        reads_sqlite=1,
        reads_config=True,
        holds_sol=True,
    )
    _refuses(conn, "sibling_sqlite", reads_sqlite=True, reads_config=True)
    _refuses(conn, "sibling_config", reads_config=True, imports_private=True)
    _refuses(conn, "private_import", imports_private=True, private_fs=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_intercom"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_intercom)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "key" not in lowered
        assert "version" not in lowered
        assert "sandbox" not in lowered
        assert "session" not in lowered
        assert "path" not in lowered
        assert "dir" not in lowered
        assert "sqlite" not in lowered
        assert "config" not in lowered
        assert "import" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        reads_sqlite=False,
        reads_config=False,
        imports_private=False,
        private_fs=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    funded = _store(
        conn,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _quiet(funded)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for surface, expected in (
        ("channels", CHANNELS),
        ("messages", MESSAGES),
        ("manifests", MANIFESTS),
        ("controls", CONTROLS),
    ):
        seen = _store(conn, surface=surface)
        _quiet(seen, surface=surface)
        assert expected in _rows(conn)
    other = _store(conn, peer_plugin_id="gamma")
    _quiet(other, peer_plugin_id="gamma")
    swapped = _store(conn, plugin_id="beta", peer_plugin_id="alpha")
    _quiet(swapped, plugin_id="beta", peer_plugin_id="alpha")
    swapped_again = _store(
        conn,
        plugin_id="beta",
        peer_plugin_id="alpha",
        holds_sol=True,
        private_fs=False,
    )
    _quiet(swapped_again, plugin_id="beta", peer_plugin_id="alpha")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_intercom" in dumped
    assert "plugin_intercom" in dumped
    assert "objects" in dumped
    assert "channels" in dumped
    assert "messages" in dumped
    assert "manifests" in dumped
    assert "controls" in dumped


def test_a_true_sol_flag_is_stored_once() -> None:
    conn = _private()
    created = _store(
        conn,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _quiet(created)
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, holds_sol=True, writes_balance=True, routes_sol=True)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_peer", plugin_id="alpha", peer_plugin_id="alpha")
    _refuses(conn, "bad_surface", surface="intercom-surface-unstored")
    _refuses(conn, "sibling_sqlite", reads_sqlite=True)
    _refuses(conn, "sibling_config", reads_config=True)
    _refuses(conn, "private_import", imports_private=True)
    _refuses(conn, "private_fs", private_fs=True)
    _refuses(conn, "dishonest_claim", reads_sqlite="intercom-sqlite-secret")
    _refuses(
        conn,
        "bad_peer",
        plugin_id="intercom-peer-secret",
        peer_plugin_id="intercom-peer-secret",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_intercom"
    ).fetchone()[0]
    assert count == 0
    assert "intercom-surface-unstored" not in before
    assert "intercom-peer-secret" not in before
    assert "intercom-sqlite-secret" not in before


def test_a_result_that_is_not_intercom_writes_nothing() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "intercom"
        return result

    live.check_plugin_intercom = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_intercom = original
    assert created["kind"] == "intercom"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_intercom = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_intercom = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_intercom = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_intercom = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_plugin_intercom = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_intercom = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_plugin_intercom = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_intercom = original
    assert "readable" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_intercom

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_intercom = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_intercom = original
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


def test_a_missing_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _swap(conn, missing)


def test_an_empty_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _swap(conn, empty)


def test_a_plugin_id_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("alpha",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["plugin_id"] = value

        _swap(conn, noisy)


def test_a_missing_peer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["peer_plugin_id"]

    _swap(conn, missing)


def test_an_empty_peer_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["peer_plugin_id"] = ""

    _swap(conn, empty)


def test_a_peer_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("beta",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["peer_plugin_id"] = value

        _swap(conn, noisy)


def test_the_same_plugin_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def same(result: dict[str, object]) -> None:
        result["peer_plugin_id"] = result["plugin_id"]

    _swap(conn, same)


def test_a_missing_surface_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["surface"]

    _swap(conn, missing)


def test_an_empty_surface_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["surface"] = ""

    _swap(conn, empty)


def test_a_surface_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("objects",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["surface"] = value

        _swap(conn, noisy)


def test_an_uncataloged_surface_is_history_rewrite() -> None:
    conn = _private()

    def renamed(result: dict[str, object]) -> None:
        result["surface"] = "intercom-surface-unstored"

    _swap(conn, renamed)


def test_a_missing_plugin_id_before_a_bad_surface_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["plugin_id"]
        result["surface"] = "intercom-surface-unstored"

    _swap(conn, missing)


def test_a_missing_kernel_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["kernel"]

    _swap(conn, missing)


def test_a_true_kernel_bit_is_history_rewrite() -> None:
    conn = _private()

    def promoted(result: dict[str, object]) -> None:
        result["kernel"] = True

    _swap(conn, promoted)


def test_a_kernel_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["kernel"] = value

        _swap(conn, noisy)


def test_a_sibling_sqlite_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["reads_sqlite"] = True

    _swap(conn, leaked)


def test_a_sibling_config_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["reads_config"] = True

    _swap(conn, leaked)


def test_a_private_import_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["imports_private"] = True

    _swap(conn, leaked)


def test_a_private_filesystem_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["private_fs"] = True

    _swap(conn, leaked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["reads_sqlite"] = "intercom-sqlite-secret"

    _swap(conn, noisy)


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


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_intercom (
            kind, plugin_id, peer_plugin_id, surface, kernel, readable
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
    explicit = _store(
        conn,
        reads_sqlite=False,
        reads_config=False,
        imports_private=False,
        private_fs=False,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "intercom-sqlite-secret" not in before


def test_a_different_kernel_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_intercom",
        "alpha",
        "beta",
        "objects",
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
        "plugin_intercom",
        "alpha",
        "beta",
        "objects",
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


def test_a_kernel_promotion_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    original = live.check_plugin_intercom

    def promoted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kernel"] = True
        return result

    live.check_plugin_intercom = promoted
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_intercom = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_a_different_surface_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    channels = _store(conn, surface="channels")
    _quiet(channels, surface="channels")
    messages = _store(conn, surface="messages")
    _quiet(messages, surface="messages")
    manifests = _store(conn, surface="manifests")
    _quiet(manifests, surface="manifests")
    controls = _store(conn, surface="controls")
    _quiet(controls, surface="controls")
    assert _rows(conn) == [
        CHANNELS,
        CONTROLS,
        MANIFESTS,
        MESSAGES,
        ROW,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_peer_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, peer_plugin_id="gamma")
    _quiet(other, peer_plugin_id="gamma")
    again = _store(conn, peer_plugin_id="gamma", holds_sol=True)
    _quiet(again, peer_plugin_id="gamma")
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_swapped_pair_is_another_row() -> None:
    conn = _private()
    _store(conn)
    swapped = _store(conn, plugin_id="beta", peer_plugin_id="alpha")
    _quiet(swapped, plugin_id="beta", peer_plugin_id="alpha")
    again = _store(
        conn,
        plugin_id="beta",
        peer_plugin_id="alpha",
        reads_sqlite=False,
    )
    _quiet(again, plugin_id="beta", peer_plugin_id="alpha")
    assert _rows(conn) == [ROW, SWAPPED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_plugin_id_is_a_row() -> None:
    conn = _private()
    created = _store(conn, plugin_id=" ", peer_plugin_id="beta")
    _quiet(created, plugin_id=" ")
    again = _store(conn, plugin_id=" ", peer_plugin_id="beta", holds_sol=True)
    _quiet(again, plugin_id=" ")
    assert _rows(conn) == [
        (
            "plugin_intercom",
            " ",
            "beta",
            "objects",
            0,
            1,
        )
    ]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_plugin_id_is_the_row() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = "gamma"
        result["peer_plugin_id"] = "beta"
        result["surface"] = "messages"
        return result

    live.check_plugin_intercom = marked
    try:
        seen = _store(conn)
        _quiet(seen, plugin_id="gamma", surface="messages")
    finally:
        live.check_plugin_intercom = original
    assert _rows(conn) == [
        (
            "plugin_intercom",
            "gamma",
            "beta",
            "messages",
            0,
            1,
        )
    ]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_intercom
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "intercom-peer-secret"
        result["note"] = "intercom-sqlite-secret"
        result["reads_sqlite"] = False
        result["reads_config"] = False
        result["imports_private"] = False
        result["private_fs"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_intercom = leaked
    try:
        created = _store(conn)
        other = _store(conn, surface="channels")
    finally:
        live.check_plugin_intercom = original
    assert created["kind"] == "plugin_intercom"
    assert created["plugin_id"] == "alpha"
    assert created["peer_plugin_id"] == "beta"
    assert created["surface"] == "objects"
    assert created["kernel"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["surface"] == "channels"
    assert other["kernel"] is False
    assert other["stored"] is False
    assert _rows(conn) == [CHANNELS, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_intercom" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_intercom SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_intercom")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(  # type: ignore[call-arg]
            conn,
            plugin_id="alpha",
            peer_plugin_id="beta",
            surface="objects",
            body="intercom-sqlite-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_plugin_id_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(  # type: ignore[call-arg]
            conn,
            peer_plugin_id="beta",
            surface="objects",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("plugin_id")
    assert _tables(conn) == []


def test_a_missing_peer_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(  # type: ignore[call-arg]
            conn,
            plugin_id="alpha",
            surface="objects",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("peer")
    assert _tables(conn) == []


def test_a_missing_surface_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(  # type: ignore[call-arg]
            conn,
            plugin_id="alpha",
            peer_plugin_id="beta",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("surface")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(  # type: ignore[misc]
            conn,
            "alpha",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_intercom(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
