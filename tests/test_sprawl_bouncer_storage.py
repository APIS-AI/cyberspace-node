"""A bouncer table is a claim. This check does not open the file."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_bouncer_storage import ObservationError, check_bouncer_storage


_DIR = "plugins/installed/sprawl.executable_bouncer/data"


def _call(**overrides):
    kwargs = {
        "table": "room_rules",
        "plugin_id": "sprawl.executable_bouncer",
        "data_dir": _DIR,
    }
    kwargs.update(overrides)
    return check_bouncer_storage(**kwargs)


def test_room_rules_stay_closed():
    seen = _call(default_mode="deny", capacity_limit=4)
    assert seen["opened"] is False
    assert seen["created"] is False
    assert seen["table"] == "room_rules"
    assert seen["columns"] == ("room_id", "default_mode", "capacity_limit", "updated_at")
    assert seen["default_mode"] == "deny"
    assert seen["capacity_limit"] == 4
    assert seen["capacity_nullable"] is True
    assert seen["file"] == "state.sqlite"
    assert seen["host_audit"] is False
    assert seen["holds_sol"] is False


def test_a_null_capacity_is_still_an_integer_column():
    seen = _call(capacity_limit=None, default_mode="allow")
    assert seen["capacity_limit"] is None
    assert seen["default_mode"] == "allow"


@pytest.mark.parametrize(
    "table,columns",
    (
        ("identity_allowlist", ("room_id", "identity_id", "note", "created_at")),
        ("identity_denylist", ("room_id", "identity_id", "reason", "created_at")),
        (
            "admission_log",
            (
                "join_request_id",
                "room_id",
                "identity_id",
                "decision",
                "reason",
                "decided_at",
                "confirmed_join_at",
            ),
        ),
    ),
)
def test_the_other_tables_name_their_columns(table, columns):
    seen = _call(table=table, columns=columns)
    assert seen["columns"] == columns
    assert seen["opened"] is False
    assert seen["capacity_nullable"] is False
    assert seen["confirmation_delivered"] is False


def test_an_admission_row_pairs_the_reason():
    seen = _call(table="admission_log", decision="deny", reason="denylist_match")
    assert seen["decision"] == "deny"
    assert seen["reason"] == "denylist_match"
    allowed = _call(table="admission_log", decision="allow", reason="default_allow")
    assert allowed["decision"] == "allow"


@pytest.mark.parametrize(
    "decision,reason,code",
    (
        ("allow", "denylist_match", "reason_mismatch"),
        ("deny", "allowlist_match", "reason_mismatch"),
        ("allow", "because", "bad_reason"),
        ("maybe", "default_deny", "bad_decision"),
        (None, "default_deny", "decision_missing"),
        ("deny", None, "reason_missing"),
    ),
)
def test_a_mismatched_admission_reason_is_refused(decision, reason, code):
    with pytest.raises(ObservationError) as caught:
        _call(table="admission_log", decision=decision, reason=reason)
    assert caught.value.code == code


@pytest.mark.parametrize(
    "overrides,code",
    (
        ({"table": "core.users"}, "bad_table"),
        ({"plugin_id": "sprawl.other"}, "bad_plugin"),
        ({"file_name": "core.sqlite"}, "bad_file"),
        ({"data_dir": "plugins/installed/sprawl.executable_bouncer"}, "bad_dir"),
        ({"data_dir": _DIR + "/../../core"}, "bad_dir"),
        ({"columns": ("room_id",)}, "bad_columns"),
        ({"columns": ["room_id", "default_mode", "capacity_limit", "updated_at"]}, "bad_columns"),
        ({"default_mode": "maybe"}, "bad_mode"),
        ({"capacity_limit": True}, "bad_capacity"),
        ({"capacity_limit": 1.5}, "bad_capacity"),
        ({"table": "identity_allowlist", "default_mode": "allow"}, "not_this_table"),
        ({"table": "identity_denylist", "decision": "deny"}, "not_this_table"),
        ({"host_audit": True}, "not_host_audit"),
        ({"core_table": True}, "core_table"),
        ({"opens": True}, "does_not_open"),
        ({"creates": True}, "does_not_create"),
        ({"outside_storage": True}, "outside_storage"),
        ({"confirms_join": True}, "unsupported_signal"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
    ),
)
def test_the_file_stays_plugin_local(overrides, code):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code
