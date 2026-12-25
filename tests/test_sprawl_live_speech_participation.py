"""A speech participation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_participation as live  # noqa: E402
import sprawl_speech_participation as participation  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "action",
    "target",
    "accepted",
    "registry_presence",
    "canonical_search",
    "relay_eligible",
    "private_world_remains",
    "readable",
]

ACTIONS = (
    "suspend",
    "delist",
    "ban",
)

TARGETS = (
    "node",
    "identity",
    "group",
    "relay",
)

GROUNDS = (
    "infrastructure_abuse",
    "lawful_boundary",
    "operational_boundary",
)

SUSPEND_NODE = (
    "speech_participation",
    "suspend",
    "node",
    1,
    0,
    0,
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-participation-")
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
        "action": "suspend",
        "target": "node",
        "ground": "infrastructure_abuse",
        "private_world_remains": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_participation(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind,
                action,
                target,
                accepted,
                registry_presence,
                canonical_search,
                relay_eligible,
                private_world_remains,
                readable
            FROM live_speech_participation
            ORDER BY action, target
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except participation.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    action: str = "suspend",
    target: str = "node",
) -> None:
    assert result == {
        "accepted": True,
        "action": action,
        "target": target,
        "registry_presence": False,
        "canonical_search": False,
        "relay_eligible": False,
        "private_world_remains": True,
    }
    assert type(result["action"]) is str
    assert type(result["target"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert type(result["registry_presence"]) is bool
    assert result["registry_presence"] is False
    assert type(result["canonical_search"]) is bool
    assert result["canonical_search"] is False
    assert type(result["relay_eligible"]) is bool
    assert result["relay_eligible"] is False
    assert type(result["private_world_remains"]) is bool
    assert result["private_world_remains"] is True
    assert "kind" not in result
    assert "ground" not in result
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
    assert "participation-secret" not in rendered
    assert "participation-unstored" not in rendered
    assert "participation-subclass-print" not in rendered
    assert "ideology" not in rendered


def _stays_off(dumped: str) -> None:
    assert "participation-secret" not in dumped
    assert "participation-unstored" not in dumped
    assert "participation-subclass-print" not in dumped
    assert "action_missing" not in dumped
    assert "target_missing" not in dumped
    assert "ground_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "action_unknown" not in dumped
    assert "target_unknown" not in dumped
    assert "ideology_governance_refused" not in dumped
    assert "ground_unknown" not in dumped
    assert "private_world_erased" not in dumped
    assert "ideology" not in dumped
    assert "infrastructure_abuse" not in dumped
    assert "lawful_boundary" not in dumped
    assert "operational_boundary" not in dumped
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
    _refuses(conn, "action_missing", action="")
    _refuses(conn, "action_missing", action="", target="")
    _refuses(conn, "action_missing", action="", ground="ideology")
    _refuses(conn, "action_missing", action="", private_world_remains=None)
    _refuses(conn, "action_missing", action="", private_world_remains=False)
    _refuses(conn, "action_missing", action=None)
    _refuses(conn, "action_missing", action=0)
    _refuses(conn, "action_missing", action=True)
    _refuses(conn, "action_missing", action=b"suspend")
    _refuses(conn, "action_missing", action=_Text(""))
    _refuses(conn, "action_missing", action=_Text(" "))
    _refuses(conn, "action_missing", action=_Text("suspend"))
    _refuses(conn, "action_missing", action=_Text("mute"))
    for action in ACTIONS:
        _refuses(conn, "action_missing", action=_Text(action))
    _refuses(conn, "target_missing", target="")
    _refuses(conn, "target_missing", target="", ground="")
    _refuses(conn, "target_missing", target="", private_world_remains=None)
    _refuses(conn, "target_missing", target=None)
    _refuses(conn, "target_missing", target=0)
    _refuses(conn, "target_missing", target=b"node")
    _refuses(conn, "target_missing", target=_Text(""))
    _refuses(conn, "target_missing", target=_Text("node"))
    for target in TARGETS:
        _refuses(conn, "target_missing", target=_Text(target))
    _refuses(conn, "ground_missing", ground="")
    _refuses(conn, "ground_missing", ground="", private_world_remains=None)
    _refuses(conn, "ground_missing", ground="", private_world_remains=False)
    _refuses(conn, "ground_missing", ground=None)
    _refuses(conn, "ground_missing", ground=0)
    _refuses(conn, "ground_missing", ground=b"infrastructure_abuse")
    _refuses(conn, "ground_missing", ground=_Text(""))
    _refuses(conn, "ground_missing", ground=_Text("ideology"))
    _refuses(conn, "ground_missing", ground=_Text("infrastructure_abuse"))
    for ground in GROUNDS:
        _refuses(conn, "ground_missing", ground=_Text(ground))
    _refuses(conn, "dishonest_claim", private_world_remains=None)
    _refuses(conn, "dishonest_claim", private_world_remains=1)
    _refuses(conn, "dishonest_claim", private_world_remains=0)
    _refuses(conn, "dishonest_claim", private_world_remains="true")
    _refuses(conn, "dishonest_claim", private_world_remains="True")
    _refuses(conn, "dishonest_claim", private_world_remains=b"1")
    _refuses(conn, "dishonest_claim", private_world_remains=_Text("True"))
    _refuses(
        conn,
        "dishonest_claim",
        action="mute",
        private_world_remains=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        target="room",
        private_world_remains=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        ground="ideology",
        private_world_remains=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        ground="offense",
        private_world_remains=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        action=" ",
        private_world_remains=None,
    )
    _refuses(conn, "action_unknown", action="mute")
    _refuses(conn, "action_unknown", action="mute", target="room")
    _refuses(conn, "action_unknown", action=" ")
    _refuses(conn, "action_unknown", action=" ", private_world_remains=False)
    _refuses(conn, "action_unknown", action="SUSPEND")
    _refuses(conn, "action_unknown", action="suspend ")
    _refuses(
        conn,
        "action_unknown",
        action="mute",
        ground="ideology",
    )
    _refuses(conn, "target_unknown", target="room")
    _refuses(conn, "target_unknown", target="room", ground="ideology")
    _refuses(conn, "target_unknown", target=" ")
    _refuses(conn, "target_unknown", target="NODE")
    _refuses(conn, "target_unknown", target="node ")
    _refuses(conn, "ideology_governance_refused", ground="ideology")
    _refuses(
        conn,
        "ideology_governance_refused",
        ground="ideology",
        private_world_remains=False,
    )
    _refuses(conn, "ground_unknown", ground="offense")
    _refuses(
        conn,
        "ground_unknown",
        ground="offense",
        private_world_remains=False,
    )
    _refuses(conn, "ground_unknown", ground=" ")
    _refuses(conn, "ground_unknown", ground=" ", private_world_remains=False)
    _refuses(conn, "ground_unknown", ground="IDEOLOGY")
    _refuses(conn, "ground_unknown", ground="ideology ")
    _refuses(conn, "ground_unknown", ground="INFRASTRUCTURE_ABUSE")
    _refuses(conn, "ground_unknown", ground="infrastructure_abuse ")
    _refuses(conn, "ground_unknown", ground="participation-secret")
    _refuses(conn, "private_world_erased", private_world_remains=False)
    for ground in GROUNDS:
        _refuses(
            conn,
            "private_world_erased",
            ground=ground,
            private_world_remains=False,
        )


def test_a_participation_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [SUSPEND_NODE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    for ground in GROUNDS:
        explicit = _store(conn, ground=ground)
        _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SUSPEND_NODE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_participation)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_participation"]


def test_each_action_and_target_is_another_row() -> None:
    conn = _private()
    seen = []
    for action in ACTIONS:
        for target in TARGETS:
            created = _store(conn, action=action, target=target)
            _claim(created, action, target)
            seen.append(
                (
                    "speech_participation",
                    action,
                    target,
                    1,
                    0,
                    0,
                    0,
                    1,
                    1,
                )
            )
            for ground in GROUNDS:
                again = _store(
                    conn,
                    action=action,
                    target=target,
                    ground=ground,
                )
                _claim(again, action, target)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for action in ACTIONS:
        for target in TARGETS:
            _store(conn, action=action, target=target)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert len(_rows(conn)) == 12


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
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_speech_participation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_participation = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_participation_writes_nothing() -> None:
    original = live.check_speech_participation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_jurisdiction"
        return result

    live.check_speech_participation = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["kind"] == "speech_jurisdiction"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_participation = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_participation = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["stored"] is False
    assert created["action"] == "suspend"
    assert created["target"] == "node"
    assert created["accepted"] is True
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_participation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_participation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_participation = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_participation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_participation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_participation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_participation = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_participation = original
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
        result["kind"] = _KindName("speech_participation")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_participation_writes_nothing() -> None:
    original = live.check_speech_participation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_jurisdiction")
        return result

    live.check_speech_participation = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["kind"] == "speech_jurisdiction"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_action_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("action", None)

    _swap(conn, dropped)


def test_an_empty_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _swap(conn, empty)


def test_an_action_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["action"] = 1

    _swap(conn, number)


def test_a_returned_action_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action"] = _Text("suspend")

    _swap(conn, named)


def test_an_action_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "mute"

    _swap(conn, other)


def test_a_missing_target_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("target", None)

    _swap(conn, dropped)


def test_an_empty_target_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["target"] = ""

    _swap(conn, empty)


def test_a_target_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["target"] = 1

    _swap(conn, number)


def test_a_returned_target_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["target"] = _Text("node")

    _swap(conn, named)


def test_a_target_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["target"] = "room"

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


def test_a_missing_registry_presence_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("registry_presence", None)

    _swap(conn, dropped)


def test_a_true_registry_presence_is_history_rewrite() -> None:
    conn = _private()

    def present(result: dict[str, object]) -> None:
        result["registry_presence"] = True

    _swap(conn, present)


def test_a_registry_presence_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["registry_presence"] = 0

    _swap(conn, number)


def test_a_missing_canonical_search_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("canonical_search", None)

    _swap(conn, dropped)


def test_a_true_canonical_search_is_history_rewrite() -> None:
    conn = _private()

    def present(result: dict[str, object]) -> None:
        result["canonical_search"] = True

    _swap(conn, present)


def test_a_missing_relay_eligible_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("relay_eligible", None)

    _swap(conn, dropped)


def test_a_true_relay_eligible_is_history_rewrite() -> None:
    conn = _private()

    def present(result: dict[str, object]) -> None:
        result["relay_eligible"] = True

    _swap(conn, present)


def test_a_missing_private_world_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("private_world_remains", None)

    _swap(conn, dropped)


def test_a_false_private_world_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def erased(result: dict[str, object]) -> None:
        result["private_world_remains"] = False

    _swap(conn, erased)


def test_a_private_world_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["private_world_remains"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "ground",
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


def test_a_ground_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["ground"] = "participation-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("participation-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ground"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_participation = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_participation = original
    assert created["ground"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["action"] == "suspend"
    assert created["target"] == "node"
    assert created["accepted"] is True
    assert created["registry_presence"] is False
    assert created["private_world_remains"] is True
    assert _rows(conn) == [SUSPEND_NODE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "ground" not in dumped
    assert "infrastructure_abuse" not in dumped
    assert "fee" not in dumped
    assert "participation-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_participation (
            kind,
            action,
            target,
            accepted,
            registry_presence,
            canonical_search,
            relay_eligible,
            private_world_remains,
            readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_pair_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, SUSPEND_NODE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    for ground in GROUNDS:
        explicit = live.store_speech_participation(
            conn,
            **_fields(ground=ground),
        )
        _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SUSPEND_NODE]
    _stays_off(before)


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
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            0,
            0,
            0,
            0,
            1,
            1,
        ),
    )


def test_a_planted_registry_presence_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            1,
            1,
            0,
            0,
            1,
            1,
        ),
    )


def test_a_planted_canonical_search_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            1,
            0,
            1,
            0,
            1,
            1,
        ),
    )


def test_a_planted_relay_eligible_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            1,
            0,
            0,
            1,
            1,
            1,
        ),
    )


def test_a_planted_private_world_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            1,
            0,
            0,
            0,
            0,
            1,
        ),
    )


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_participation",
            "suspend",
            "node",
            1,
            0,
            0,
            0,
            1,
            0,
        ),
    )


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "participation-secret"
        result["note"] = "participation-unstored"
        result["ground"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_participation = leaked
    try:
        created = _store(conn, action="delist", target="identity")
        other = _store(conn, action="ban", target="relay")
    finally:
        live.check_speech_participation = original
    assert created["action"] == "delist"
    assert created["target"] == "identity"
    assert created["accepted"] is True
    assert other["action"] == "ban"
    assert other["target"] == "relay"
    assert _rows(conn) == [
        (
            "speech_participation",
            "ban",
            "relay",
            1,
            0,
            0,
            0,
            1,
            1,
        ),
        (
            "speech_participation",
            "delist",
            "identity",
            1,
            0,
            0,
            0,
            1,
            1,
        ),
    ]
    dumped = _dump(conn)
    assert "participation-secret" not in dumped
    assert "participation-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "ground" not in dumped
    assert "infrastructure_abuse" not in dumped
    assert "fee" not in dumped
    assert "speech_participation" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_participation
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "participation-secret"
        return result

    live.check_speech_participation = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_participation = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SUSPEND_NODE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_speech_participation SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_participation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [SUSPEND_NODE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            **_fields(body="participation-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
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
        live.store_speech_participation(  # type: ignore[misc]
            conn,
            "suspend",
            "node",
            "infrastructure_abuse",
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_participation(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_ground_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            action="suspend",
            target="node",
            private_world_remains=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("ground")
    assert _tables(conn) == []


def test_a_missing_private_world_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            action="suspend",
            target="node",
            ground="infrastructure_abuse",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("private_world_remains")
    assert _tables(conn) == []


def test_a_missing_target_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_participation(  # type: ignore[call-arg]
            conn,
            action="suspend",
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("target")
    assert _tables(conn) == []
