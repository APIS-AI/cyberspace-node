"""The wider execute shape is a claim. This check does not run it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_action_execute import (
    ObservationError,
    check_plugin_action_execute,
)


def _deny(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "action_id": "room.deny_join",
        "target": {"room_id": "room-uuid"},
        "arguments": {
            "join_request_id": "join-uuid",
            "reason": "denied by executable bouncer",
        },
        "request_id": "r4",
    }
    payload.update(overrides)
    return payload


def _expect(code: str, **payload: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_action_execute(**payload)
    assert caught.value.code == code


def test_a_deny_names_the_target_and_drops_the_values() -> None:
    observed = check_plugin_action_execute(**_deny())
    assert observed == {
        "kind": "plugin_action_execute",
        "readable": True,
        "stored": False,
        "joins": False,
        "executed": False,
        "final": False,
        "async_allowed": True,
        "correlated": True,
        "action_id": "room.deny_join",
        "target_keys": ("room_id",),
        "arguments_present": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "room-uuid" not in observed.values()
    assert "join-uuid" not in observed.values()
    assert "denied by executable bouncer" not in observed.values()
    assert "r4" not in observed.values()


def test_an_allow_uses_the_same_shape() -> None:
    observed = check_plugin_action_execute(**_deny(action_id="room.allow_join"))
    assert observed["action_id"] == "room.allow_join"
    assert observed["executed"] is False
    assert observed["final"] is False


def test_empty_arguments_are_still_present() -> None:
    observed = check_plugin_action_execute(**_deny(arguments={}))
    assert observed["arguments_present"] is True
    assert observed["executed"] is False


def test_target_keys_are_sorted_and_not_cataloged_here() -> None:
    observed = check_plugin_action_execute(
        **_deny(
            action_id="room.custom",
            target={"join_request_id": "join-1", "room_id": "room-1"},
        )
    )
    assert observed["action_id"] == "room.custom"
    assert observed["target_keys"] == ("join_request_id", "room_id")
    assert observed["executed"] is False
    assert "room-1" not in observed.values()
    assert "join-1" not in observed.values()


def test_a_blank_request_id_is_still_present() -> None:
    observed = check_plugin_action_execute(**_deny(request_id=" "))
    assert observed["correlated"] is True
    assert " " not in observed.values()


@pytest.mark.parametrize("blank", ("", None))
def test_the_action_id_is_present(blank: object) -> None:
    _expect("action_id_missing", **_deny(action_id=blank))


def test_the_target_is_one_object_of_ids() -> None:
    _expect("target_missing", **_deny(target=None))
    _expect("bad_target", **_deny(target={}))
    _expect("bad_target", **_deny(target=[]))
    _expect("bad_target", **_deny(target={"room_id": ""}))
    _expect("bad_target", **_deny(target={"room_id": 1}))
    _expect("bad_target", **_deny(target={"": "room-1"}))
    _expect("bad_target", **_deny(target={1: "room-1"}))


def test_the_arguments_are_an_object() -> None:
    _expect("arguments_missing", **_deny(arguments=None))
    _expect("bad_arguments", **_deny(arguments=[]))
    _expect("bad_arguments", **_deny(arguments="reason"))


@pytest.mark.parametrize("blank", ("", None))
def test_the_response_names_the_request(blank: object) -> None:
    _expect("not_correlated", **_deny(request_id=blank))


def test_the_call_may_finish_later() -> None:
    _expect("must_be_sync", **_deny(may_be_async=False))
    _expect("may_be_async", **_deny(may_be_async=1))


def test_immediate_finality_is_refused() -> None:
    _expect("not_final", **_deny(assumes_final=True))
    _expect("assumes_final", **_deny(assumes_final="yes"))


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("executes", "does_not_execute"),
        ("joins", "does_not_join"),
        ("stores", "does_not_store"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_action_does_not_run(field: str, code: str) -> None:
    _expect(code, **_deny(**{field: True}))


@pytest.mark.parametrize(
    "field",
    ("executes", "joins", "stores", "holds_sol", "writes_balance", "routes_sol"),
)
def test_a_flag_is_a_bool(field: str) -> None:
    _expect(field, **_deny(**{field: 0}))


def test_positional_arguments_are_refused() -> None:
    with pytest.raises(TypeError):
        check_plugin_action_execute("room.deny_join", {"room_id": "room-1"}, {}, "r4")
