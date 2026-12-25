from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_group as groups  # noqa: E402
import sprawl_live_group as live  # noqa: E402


COLUMNS = ["group_id", "group_scope", "free", "collected"]

LOCAL_ROW = ("group-owners", "local", 1, 0)
NETWORK_ROW = ("group-owners", "network", 0, 0)
OTHER_ROW = ("group-other", "local", 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-group-")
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
    body: dict[str, object] = {
        "group_id": "group-owners",
        "group_key": "owners-guild",
        "group_scope": "local",
        "display_name": "Owners Guild",
        "owner_identity_id": "id-owner-guild",
        "default_room_id": "room-guild",
        "description": "household-guild",
        "image_url": "",
        "visibility": "",
        "status": "",
        "metadata": {},
        "node_ids": ["node-guild-a"],
        "governing": True,
        "another_governing": False,
        "owner_default": True,
        "is_plugin": False,
        "social_kind": None,
        "collects_fee": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_group(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT group_id, group_scope, free, collected
            FROM live_group
            ORDER BY group_id, group_scope
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except groups.GroupError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["fee_collected"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "Owners Guild" not in dumped
    assert "household-guild" not in dumped
    assert "renamed-guild" not in dumped
    assert "id-owner-guild" not in dumped
    assert "room-guild" not in dumped
    assert "node-guild-a" not in dumped
    assert "node-guild-b" not in dumped
    assert "node-guild-c" not in dumped
    assert "owners-guild" not in dumped
    assert "guild-org" not in dumped
    assert "fee_program" not in dumped


def test_a_local_group_records_the_group() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["group_id"] == "group-owners"
    assert created["group_scope"] == "local"
    assert created["free"] is True
    assert created["portable"] is False
    assert created["governing"] is True
    assert created["owner_default"] is True
    assert created["node_ids"] == ["node-guild-a"]
    assert _tables(conn) == ["live_group"]
    assert "live_portal_pair" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_group)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "node" not in lowered
        assert "name" not in lowered
        assert "room" not in lowered
        assert "owner" not in lowered
        assert "key" not in lowered
        assert "social" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        description="renamed-guild",
        node_ids=["node-guild-c"],
        image_url="https://example.test/owners.png",
    )
    _quiet(again)
    assert again["description"] == "renamed-guild"
    assert again["node_ids"] == ["node-guild-c"]
    assert again["free"] is True
    assert again["group_scope"] == "local"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    quiet = _store(conn, governing=False, owner_default=False, node_ids=[])
    _quiet(quiet)
    assert quiet["governing"] is False
    assert quiet["owner_default"] is False
    assert quiet["free"] is True
    assert quiet["node_ids"] == []
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "second_governor", another_governing=True)
    _refuses(
        conn,
        "local_scope",
        node_ids=["node-guild-a", "node-guild-b"],
        owner_default=False,
        governing=False,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    network = _store(
        conn,
        group_scope="network",
        node_ids=["node-guild-a", "node-guild-b"],
        owner_default=False,
        governing=True,
        social_kind="guild-org",
    )
    _quiet(network)
    assert network["group_scope"] == "network"
    assert network["free"] is False
    assert network["portable"] is True
    assert network["payment_path"] == "fee_program"
    assert network["node_ids"] == ["node-guild-a", "node-guild-b"]
    wider = _store(
        conn,
        group_scope="network",
        node_ids=["node-guild-a", "node-guild-b", "node-guild-c"],
        owner_default=False,
        social_kind="guild-org",
    )
    _quiet(wider)
    assert wider["free"] is False
    assert wider["node_ids"] == ["node-guild-a", "node-guild-b", "node-guild-c"]
    _refuses(
        conn,
        "collects_fee",
        group_scope="network",
        node_ids=["node-guild-a", "node-guild-b"],
        owner_default=False,
        collects_fee=True,
    )
    assert _rows(conn) == [LOCAL_ROW, NETWORK_ROW]
    dumped = _dump(conn)
    assert "group-owners" in dumped
    assert "local" in dumped
    assert "network" in dumped
    _stays_off(dumped)


def test_a_refused_group_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"group_id": ""}),
        ("id_missing", {"group_id": None}),
        ("id_missing", {"group_key": ""}),
        ("id_missing", {"owner_identity_id": ""}),
        ("id_missing", {"node_ids": "node-guild-a"}),
        ("id_missing", {"node_ids": [""]}),
        ("name_missing", {"display_name": ""}),
        ("bad_scope", {"group_scope": ""}),
        ("bad_scope", {"group_scope": "public"}),
        ("bad_scope", {"metadata": "seat"}),
        ("chat_missing", {"default_room_id": ""}),
        (
            "local_scope",
            {
                "node_ids": ["node-guild-a", "node-guild-b"],
                "owner_default": False,
                "governing": False,
            },
        ),
        (
            "collects_fee",
            {
                "group_scope": "network",
                "node_ids": ["node-guild-a", "node-guild-b"],
                "owner_default": False,
                "collects_fee": True,
            },
        ),
        ("second_governor", {"another_governing": True}),
        (
            "owner_default_scope",
            {
                "group_scope": "network",
                "node_ids": ["node-guild-a"],
                "owner_default": True,
                "governing": False,
            },
        ),
        (
            "core_substrate",
            {"is_plugin": True, "owner_default": False, "governing": False},
        ),
        ("holds_sol", {"holds_sol": True, "owner_default": False, "governing": False}),
        (
            "writes_balance",
            {"writes_balance": True, "owner_default": False, "governing": False},
        ),
        (
            "routes_sol",
            {"routes_sol": True, "owner_default": False, "governing": False},
        ),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "group-owners" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "local_scope", node_ids=["node-guild-a", "node-guild-b"])
    _refuses(conn, "second_governor", another_governing=True)
    _refuses(conn, "holds_sol", holds_sol=True, owner_default=False, governing=False)
    _refuses(
        conn,
        "writes_balance",
        writes_balance=True,
        owner_default=False,
        governing=False,
    )
    _refuses(conn, "routes_sol", routes_sol=True, owner_default=False, governing=False)
    _refuses(conn, "bad_scope", group_scope="public")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_group").fetchone()[0] == 0


def test_a_different_free_or_collected_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_group (
            group_id, group_scope, free, collected
        ) VALUES ('group-owners', 'local', 0, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_group (
            group_id, group_scope, free, collected
        ) VALUES ('group-owners', 'network', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", description="renamed-guild")
    _refuses(
        conn,
        "history_rewrite",
        group_scope="network",
        node_ids=["node-guild-a", "node-guild-b"],
        owner_default=False,
        social_kind="guild-org",
    )
    _refuses(conn, "second_governor", another_governing=True)
    _refuses(conn, "holds_sol", holds_sol=True, owner_default=False, governing=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("group-owners", "local", 0, 0),
        ("group-owners", "network", 0, 1),
    ]
    other = _store(
        conn,
        group_id="group-other",
        owner_default=False,
        governing=False,
        node_ids=[],
    )
    _quiet(other)
    assert other["free"] is True
    assert _rows(conn) == [
        OTHER_ROW,
        ("group-owners", "local", 0, 0),
        ("group-owners", "network", 0, 1),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_group
    for field in ("free", "fee_collected"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_group = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_group = original
        assert created[field] == "yes"
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-owners" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_group
    for field in ("group_id", "group_scope"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_group = not_text
        try:
            created = _store(conn)
        finally:
            live.check_group = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-owners" not in dumped
        assert "local" not in dumped

    conn = _private()

    def public_scope(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["group_scope"] = "public"
        return result

    live.check_group = public_scope
    try:
        created = _store(conn)
    finally:
        live.check_group = original
    assert created["group_scope"] == "public"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "group-owners" not in _dump(conn)


def test_a_collected_fee_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_group

    def collected(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fee_collected"] = True
        return result

    live.check_group = collected
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_group = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_group = collected
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [LOCAL_ROW]
        _stays_off(_dump(conn))
    finally:
        live.check_group = original


def test_a_stored_group_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_group

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_group = stored
    try:
        _refuses(conn, "history_rewrite", group_id="group-other", owner_default=False)
        assert _tables(conn) == []
    finally:
        live.check_group = original

    kept = _store(conn, group_id="group-other", owner_default=False, governing=False)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_group = stored
    try:
        _refuses(conn, "history_rewrite", group_id="group-other", owner_default=False)
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OTHER_ROW]
    finally:
        live.check_group = original


def test_a_free_fact_that_disagrees_with_the_scope_is_history_rewrite() -> None:
    original = live.check_group
    for scope, free in (("local", False), ("network", True)):
        conn = _private()

        def disagree(
            *,
            _scope: str = scope,
            _free: bool = free,
            **kwargs: object,
        ) -> dict[str, object]:
            result = original(**kwargs)
            result["group_scope"] = _scope
            result["free"] = _free
            return result

        live.check_group = disagree
        try:
            _refuses(conn, "history_rewrite", owner_default=False, governing=False)
            assert _tables(conn) == []
        finally:
            live.check_group = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def local_not_free(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["free"] = False
        return result

    live.check_group = local_not_free
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [LOCAL_ROW]
    finally:
        live.check_group = original


def test_a_balance_fact_is_history_rewrite() -> None:
    original = live.check_group
    for field in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def changed(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = True
            return result

        live.check_group = changed
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_group = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def holds(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_group = holds
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [LOCAL_ROW]
    finally:
        live.check_group = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "second_governor", another_governing=True)
    assert "live_group" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [LOCAL_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_group SET collected = 1",
        "DELETE FROM live_group",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_group_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_group(conn, "group-owners")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("group")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_group.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_portal_pair" not in source
    assert "check_portal_pair" not in source
    assert "check_membership" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "lamports" not in source
    body = source.split("CREATE TABLE", 1)[1].split("INSERT INTO", 1)[0]
    assert "fee" not in body
    assert "node" not in body
    assert "name" not in body
    assert "owner" not in body
    assert "room" not in body
    assert "key" not in body
    assert "social" not in body
    assert "metadata" not in body
    assert "payment" not in body
    assert "balance" not in body
    assert "lamport" not in body
