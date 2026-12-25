"""A plugin manifest is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_manifest as manifest  # noqa: E402
import sprawl_live_plugin_manifest as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    plugin_type: str = "world",
    display_name: str = "Lamp",
    creator: str = "Ada",
    version: str = "1",
    required: int = 1,
    dependency_kind: str = "none",
    dependency_id: str | None = None,
    surface: str | None = None,
    dependency_declared: int = 0,
    host_resolves: int = 0,
    presence: int = 0,
    ordering: int = 0,
    same_pipes: int = 0,
    exposes: int = 0,
    control: int = 0,
    action_ids: int = 0,
    params: int = 0,
    availability: int = 0,
    hints: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_manifest",
        plugin_id,
        plugin_type,
        display_name,
        creator,
        version,
        required,
        1,
        1,
        1,
        dependency_kind,
        dependency_id,
        surface,
        dependency_declared,
        host_resolves,
        presence,
        ordering,
        same_pipes,
        exposes,
        control,
        action_ids,
        params,
        availability,
        hints,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(
    plugin_id="plugin-door",
    dependency_kind="required",
    dependency_id="plugin-map",
    surface="objects",
    dependency_declared=1,
    host_resolves=1,
    presence=1,
    ordering=1,
    same_pipes=1,
    exposes=1,
    control=1,
    action_ids=1,
    params=1,
    availability=1,
    hints=0,
)
SIGN = _row(
    plugin_id="plugin-sign",
    display_name="Sign",
    required=0,
    dependency_kind="optional",
    dependency_id="plugin-map",
    surface="channels",
    dependency_declared=1,
    host_resolves=1,
    presence=0,
    ordering=1,
    same_pipes=1,
    exposes=1,
    control=1,
    action_ids=1,
    params=1,
    availability=1,
    hints=1,
)

_COLUMNS = """
    kind, plugin_id, plugin_type, display_name, creator_display_name, version,
    required, permissions_declared, features_declared, metadata_declared,
    dependency_kind, dependency_id, surface, dependency_declared,
    host_resolves, presence, ordering, same_pipes, exposes_actions,
    control_schema, action_ids, parameter_schema, availability_defaults,
    ui_hints, privileged, reads_private, imports_private, side_channel,
    trust_exemption, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-manifest-")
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
        "plugin_id": "plugin-lamp",
        "plugin_type": "world",
        "display_name": "Lamp",
        "creator_display_name": "Ada",
        "version": "1",
        "required": True,
        "permissions_declared": True,
        "features_declared": True,
        "metadata_declared": True,
    }
    fields.update(overrides)
    return fields


def _linked(**overrides: object) -> dict[str, object]:
    fields = _fields(
        dependency_kind="required",
        dependency_id="plugin-map",
        surface="objects",
        dependency_declared=True,
        host_resolves=True,
        presence=True,
        ordering=True,
        same_pipes=True,
    )
    fields.update(overrides)
    return fields


def _exposed(**overrides: object) -> dict[str, object]:
    fields = _linked(
        exposes_actions=True,
        control_schema=True,
        action_ids=True,
        parameter_schema=True,
        availability_defaults=True,
        ui_hints=False,
    )
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_manifest(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_manifest
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except manifest.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    required: bool = True,
    dependency_kind: str = "none",
    dependency_id: str | None = None,
    surface: str | None = None,
    presence: bool = False,
    exposes_actions: bool = False,
    ui_hints: bool = False,
) -> None:
    assert result["kind"] == "plugin_manifest"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["plugin_type"] == "world"
    assert result["display_name"] == "Lamp" or result["plugin_id"] != "plugin-lamp"
    assert result["required"] is required
    assert result["permissions_declared"] is True
    assert result["features_declared"] is True
    assert result["metadata_declared"] is True
    assert result["dependency_kind"] == dependency_kind
    assert result["dependency_id"] == dependency_id
    assert result["surface"] == surface
    assert result["presence"] is presence
    assert result["exposes_actions"] is exposes_actions
    assert result["ui_hints"] is ui_hints
    assert result["privileged"] is False
    assert result["reads_private"] is False
    assert result["resolves"] is False
    assert result["grants"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "manifest-secret" not in rendered
    assert "manifest-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "manifest-secret" not in dumped
    assert "manifest-unstored" not in dumped
    assert "stored" not in dumped
    assert "resolves" not in dumped.replace("host_resolves", "")
    assert "grants" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_manifest

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_manifest = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_manifest = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_manifest

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_manifest = wrapped
    try:
        try:
            _store(conn, **overrides)
        except manifest.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_manifest = original


def test_a_plugin_manifest_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["dependency_id"] is None
    assert created["surface"] is None
    assert created["dependency_declared"] is False
    assert created["host_resolves"] is False
    assert created["ordering"] is False
    assert created["same_pipes"] is False
    assert created["control_schema"] is False
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_manifest"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, resolves=False, grants=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = live.store_plugin_manifest(conn, **_exposed(plugin_id="plugin-door"))
    _reading(
        other,
        plugin_id="plugin-door",
        dependency_kind="required",
        dependency_id="plugin-map",
        surface="objects",
        presence=True,
        exposes_actions=True,
    )
    assert other["display_name"] == "Lamp"
    assert other["ui_hints"] is False
    assert _rows(conn) == [DOOR, ROW]


def test_an_optional_dependency_records_presence_false() -> None:
    conn = _private()
    created = live.store_plugin_manifest(
        conn,
        **_fields(
            plugin_id="plugin-sign",
            display_name="Sign",
            required=False,
            dependency_kind="optional",
            dependency_id="plugin-map",
            surface="channels",
            dependency_declared=True,
            host_resolves=True,
            presence=False,
            ordering=True,
            same_pipes=True,
            exposes_actions=True,
            control_schema=True,
            action_ids=True,
            parameter_schema=True,
            availability_defaults=True,
            ui_hints=True,
        ),
    )
    assert created["plugin_id"] == "plugin-sign"
    assert created["display_name"] == "Sign"
    assert created["required"] is False
    assert created["dependency_kind"] == "optional"
    assert created["dependency_id"] == "plugin-map"
    assert created["surface"] == "channels"
    assert created["presence"] is False
    assert created["exposes_actions"] is True
    assert created["ui_hints"] is True
    assert created["grants"] is False
    assert _rows(conn) == [SIGN]


def test_each_surface_is_its_own_plugin_row() -> None:
    conn = _private()
    surfaces = ("channels", "controls", "manifests", "messages", "objects")
    for index, surface in enumerate(surfaces):
        plugin_id = f"plugin-{index}"
        seen = live.store_plugin_manifest(
            conn,
            **_linked(plugin_id=plugin_id, surface=surface),
        )
        assert seen["surface"] == surface
        assert type(seen["surface"]) is str
        assert seen["presence"] is True
    assert [row[12] for row in _rows(conn)] == list(surfaces)


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_manifest(
        conn,
        plugin_id="plugin-lamp",
        plugin_type="world",
        display_name="Lamp",
        creator_display_name="Ada",
        version="1",
        required=True,
        permissions_declared=True,
        features_declared=True,
        metadata_declared=True,
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_dependency_kind() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", dependency_kind="")
    _refuses(conn, "plugin_id_missing", plugin_id="", dependency_kind="nope")
    _refuses(
        conn,
        "plugin_id_missing",
        plugin_id=_Text("plugin-lamp"),
        dependency_kind="nope",
        plugin_type="",
    )


def test_a_bad_dependency_kind_is_checked_before_the_names() -> None:
    conn = _private()
    _refuses(conn, "bad_dependency", dependency_kind="", plugin_type="")
    _refuses(conn, "bad_dependency", dependency_kind=_Text("none"), plugin_type="")
    _refuses(conn, "bad_dependency", dependency_kind="Required")
    _refuses(conn, "bad_dependency", dependency_kind="   ")


def test_an_empty_name_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_type_missing", plugin_type="")
    _refuses(conn, "plugin_type_missing", plugin_type=_Text("world"))
    _refuses(conn, "display_name_missing", display_name="")
    _refuses(conn, "creator_display_name_missing", creator_display_name="")
    _refuses(conn, "version_missing", version="")
    _refuses(conn, "version_missing", version=_Text("1"))


def test_a_declared_field_that_is_false_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "required", required="yes")
    _refuses(conn, "permissions_declared", permissions_declared="yes")
    _refuses(conn, "permissions_missing", permissions_declared=False)
    _refuses(conn, "features_declared", features_declared=1)
    _refuses(conn, "features_missing", features_declared=False)
    _refuses(conn, "metadata_declared", metadata_declared="yes")
    _refuses(conn, "metadata_missing", metadata_declared=False)


def test_a_none_dependency_with_a_peer_or_a_flag_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "no_dependency", dependency_id="plugin-map")
    _refuses(conn, "no_dependency", surface="objects")
    _refuses(conn, "no_dependency", dependency_declared=True)
    _refuses(conn, "no_dependency", host_resolves=True)
    _refuses(conn, "no_dependency", presence=True)
    _refuses(conn, "no_dependency", ordering=True)
    _refuses(conn, "no_dependency", same_pipes=True)
    _refuses(conn, "dependency_declared", dependency_declared="yes")


def test_a_required_dependency_that_is_incomplete_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "dependency_id_missing", **_linked(dependency_id=""))
    _refuses(
        conn,
        "dependency_id_missing",
        **_linked(dependency_id=_Text("plugin-map")),
    )
    _refuses(conn, "depends_on_self", **_linked(dependency_id="plugin-lamp"))
    _refuses(conn, "bad_surface", **_linked(surface=""))
    _refuses(conn, "bad_surface", **_linked(surface="room"))
    _refuses(conn, "bad_surface", **_linked(surface=_Text("objects")))
    _refuses(conn, "not_declared", **_linked(dependency_declared=False))
    _refuses(conn, "host_resolves", **_linked(host_resolves=False))
    _refuses(conn, "ordering", **_linked(ordering=False))
    _refuses(conn, "same_pipes", **_linked(same_pipes=False))
    _refuses(conn, "presence", **_linked(presence=False))
    _refuses(
        conn,
        "optional_presence",
        **_linked(dependency_kind="optional", presence=True),
    )


def test_object_actions_that_are_incomplete_write_nothing() -> None:
    conn = _private()
    _refuses(conn, "control_schema", **_exposed(control_schema=False))
    _refuses(conn, "action_ids", **_exposed(action_ids=False))
    _refuses(conn, "parameter_schema", **_exposed(parameter_schema=False))
    _refuses(conn, "availability", **_exposed(availability_defaults=False))
    _refuses(conn, "ui_hints", **_exposed(ui_hints="no"))
    _refuses(conn, "no_actions", exposes_actions=False, ui_hints=True)
    _refuses(conn, "no_actions", exposes_actions=False, control_schema=True)
    _refuses(conn, "exposes_actions", exposes_actions="yes")


def test_a_private_path_or_a_grant_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "privileged", privileged="no")
    _refuses(conn, "privileged", privileged=True)
    _refuses(conn, "private_files", reads_private=True)
    _refuses(conn, "private_import", imports_private=True)
    _refuses(conn, "side_channel", side_channel=True)
    _refuses(conn, "trust_exemption", trust_exemption=True)
    _refuses(conn, "resolves", resolves="no")
    _refuses(conn, "does_not_resolve", resolves=True)
    _refuses(conn, "does_not_grant", grants=True)
    _refuses(conn, "joins", joins=1)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "permissions_declared",
            "features_declared",
            "metadata_declared",
            "dependency_id",
            "surface",
            "dependency_declared",
            "host_resolves",
            "presence",
            "ordering",
            "same_pipes",
            "control_schema",
            "action_ids",
            "parameter_schema",
            "availability_defaults",
            "ui_hints",
            "privileged",
            "reads_private",
            "imports_private",
            "side_channel",
            "trust_exemption",
            "resolves",
            "grants",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "stored",
            "readable",
            "accepted",
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "kind" not in created
    assert "accepted" not in created
    assert "ui_hints" not in created
    assert created["plugin_id"] == "plugin-lamp"
    assert created["exposes_actions"] is False
    assert _rows(conn) == [ROW]


def test_a_missing_required_field_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "plugin_id",
        "plugin_type",
        "display_name",
        "creator_display_name",
        "version",
        "required",
        "dependency_kind",
        "exposes_actions",
    ):

        def dropped(result: dict[str, object], field: str = name) -> None:
            result.pop(field)

        _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_returned_text_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["display_name"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["version"] = _Text("1")

    _mutate(conn, subclass)

    def peer(result: dict[str, object]) -> None:
        result["plugin_id"] = _Text("plugin-lamp")

    _mutate(conn, peer)
    assert _tables(conn) == []


def test_a_returned_dependency_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["dependency_id"] = "plugin-map"

    _mutate(conn, named)

    def blank(result: dict[str, object]) -> None:
        result["surface"] = ""

    _mutate(conn, blank)

    def kind(result: dict[str, object]) -> None:
        result["dependency_kind"] = _Text("none")

    _mutate(conn, kind)
    assert _tables(conn) == []


def test_a_required_result_with_the_wrong_presence_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["presence"] = False

    _mutate(conn, flipped, **_linked())

    def self_id(result: dict[str, object]) -> None:
        result["dependency_id"] = result["plugin_id"]

    _mutate(conn, self_id, **_linked())

    def room(result: dict[str, object]) -> None:
        result["surface"] = "room"

    _mutate(conn, room, **_linked())
    assert _tables(conn) == []


def test_an_optional_result_with_presence_true_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["presence"] = True

    _mutate(
        conn,
        flipped,
        **_linked(dependency_kind="optional", presence=False),
    )
    assert _tables(conn) == []


def test_missing_ui_hints_on_an_exposed_reading_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("ui_hints")

    _mutate(conn, dropped, **_exposed())

    def closed(result: dict[str, object]) -> None:
        result["control_schema"] = False

    _mutate(conn, closed, **_exposed())
    assert _tables(conn) == []


def test_ui_hints_false_on_an_exposed_reading_still_records() -> None:
    conn = _private()
    created = live.store_plugin_manifest(conn, **_exposed(plugin_id="plugin-door"))
    assert created["ui_hints"] is False
    assert created["exposes_actions"] is True
    assert _rows(conn) == [DOOR]


def test_a_true_action_flag_on_a_closed_reading_is_history_rewrite() -> None:
    conn = _private()

    def hinted(result: dict[str, object]) -> None:
        result["ui_hints"] = True

    _mutate(conn, hinted)
    assert _tables(conn) == []


def test_a_true_closed_bool_on_the_result_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["privileged"] = True

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_kind_that_is_not_plugin_manifest_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_promotion"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_manifest_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_manifest")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("other")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert _dump(conn) == before


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = _Text("manifest-unstored")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("manifest-unstored")

    created = _with(conn, named)
    assert created["stored"] == "manifest-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["resolves"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("manifest-secret")

    _mutate(conn, fee)

    def balance(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, balance)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["accepted"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_different_bool_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_manifest ({_COLUMNS})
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
        INSERT INTO live_plugin_manifest ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[29] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_manifest ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_display_name_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def renamed(result: dict[str, object]) -> None:
        result["display_name"] = "Lantern"

    _mutate(conn, renamed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_manifest SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_manifest")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
