"""A request and a response name their fields. This check does not send them."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_envelope_shape import (
    ObservationError,
    check_plugin_envelope_shape,
)


def _request(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "envelope_type": "request",
        "request_id": "r2",
        "op": "signal.subscribe",
        "params": {"signal": "room.on_join_request"},
    }
    payload.update(overrides)
    return payload


def _success(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "envelope_type": "response",
        "request_id": "r2",
        "ok": True,
        "result": {"subscription_id": "sub-1"},
    }
    payload.update(overrides)
    return payload


def _error(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "envelope_type": "response",
        "request_id": "r2",
        "ok": False,
        "error_code": "permission_denied",
        "error_message": "plugin may not subscribe to room.on_join_request",
    }
    payload.update(overrides)
    return payload


def _expect(code: str, **payload: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_envelope_shape(**payload)
    assert caught.value.code == code


def test_a_request_keeps_the_op_and_drops_the_body() -> None:
    observed = check_plugin_envelope_shape(**_request())
    assert observed == {
        "kind": "plugin_envelope_shape",
        "readable": True,
        "stored": False,
        "joins": False,
        "sent": False,
        "envelope_type": "request",
        "form": "request",
        "op": "signal.subscribe",
        "params_present": True,
        "result_present": False,
        "error_code": "",
        "correlated": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "r2" not in observed.values()
    assert "room.on_join_request" not in observed.values()


def test_an_empty_params_object_is_still_a_request() -> None:
    observed = check_plugin_envelope_shape(**_request(params={}))
    assert observed["params_present"] is True
    assert observed["sent"] is False


def test_a_blank_request_id_is_still_present() -> None:
    observed = check_plugin_envelope_shape(**_request(request_id=" "))
    assert observed["correlated"] is True
    assert " " not in observed.values()


def test_a_success_drops_the_result() -> None:
    observed = check_plugin_envelope_shape(**_success())
    assert observed["form"] == "success"
    assert observed["envelope_type"] == "response"
    assert observed["result_present"] is True
    assert observed["op"] == ""
    assert observed["error_code"] == ""
    assert "sub-1" not in observed.values()
    assert "r2" not in observed.values()


def test_an_empty_result_object_is_still_a_success() -> None:
    observed = check_plugin_envelope_shape(**_success(result={}))
    assert observed["result_present"] is True


def test_an_error_keeps_the_code_and_drops_the_message() -> None:
    observed = check_plugin_envelope_shape(**_error())
    assert observed["form"] == "error"
    assert observed["error_code"] == "permission_denied"
    assert observed["result_present"] is False
    assert "plugin may not subscribe to room.on_join_request" not in observed.values()
    assert "r2" not in observed.values()


def test_an_event_stays_on_the_other_check() -> None:
    _expect("not_this_shape", **_request(envelope_type="event"))


@pytest.mark.parametrize("kind", ("", None, "notice", "Request"))
def test_the_type_is_request_or_response(kind: object) -> None:
    _expect("bad_type", **_request(envelope_type=kind))


def test_a_bad_type_wins_before_a_dishonest_flag() -> None:
    _expect("bad_type", **_request(envelope_type="nope", sends=1))


@pytest.mark.parametrize("blank", ("", None, 1))
def test_the_request_id_is_present(blank: object) -> None:
    _expect("request_id_missing", **_request(request_id=blank))


@pytest.mark.parametrize("blank", ("", None))
def test_the_op_is_present(blank: object) -> None:
    _expect("op_missing", **_request(op=blank))


def test_params_are_an_object() -> None:
    _expect("params_missing", **_request(params=None))
    _expect("params", **_request(params=[]))
    _expect("params", **_request(params="signal"))


@pytest.mark.parametrize(
    "extra",
    (
        {"ok": True},
        {"ok": False},
        {"result": {}},
        {"error_code": "permission_denied"},
        {"error_message": "no"},
    ),
)
def test_a_request_does_not_carry_a_response(extra: dict[str, object]) -> None:
    _expect("not_a_response", **_request(**extra))


@pytest.mark.parametrize(
    "extra",
    (
        {"op": "signal.subscribe"},
        {"params": {}},
    ),
)
def test_a_response_does_not_carry_a_request(extra: dict[str, object]) -> None:
    _expect("not_a_request", **_success(**extra))
    _expect("not_a_request", **_error(**extra))


def test_ok_is_a_bool() -> None:
    _expect("ok_missing", **_success(ok=None))
    _expect("ok", **_success(ok=1))
    _expect("ok", **_success(ok="true"))


def test_a_success_has_no_error() -> None:
    _expect("error_on_success", **_success(error_code="permission_denied"))
    _expect("error_on_success", **_success(error_message="no"))


def test_a_success_has_a_result_object() -> None:
    _expect("result_missing", **_success(result=None))
    _expect("result", **_success(result=[]))
    _expect("result", **_success(result="ok"))


def test_an_error_has_no_result() -> None:
    _expect("result_on_error", **_error(result={}))
    _expect("result_on_error", **_error(result=[]))


@pytest.mark.parametrize("blank", ("", None, 1))
def test_the_error_code_is_present(blank: object) -> None:
    _expect("error_code_missing", **_error(error_code=blank))


@pytest.mark.parametrize("blank", ("", None, 1))
def test_the_error_message_is_present(blank: object) -> None:
    _expect("error_message_missing", **_error(error_message=blank))


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("sends", "does_not_send"),
        ("stores_body", "does_not_store"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_envelope_is_not_sent_or_stored(field: str, code: str) -> None:
    _expect(code, **_request(**{field: True}))
    _expect(code, **_success(**{field: True}))
    _expect(code, **_error(**{field: True}))


@pytest.mark.parametrize(
    "field",
    ("sends", "stores_body", "joins", "holds_sol", "writes_balance", "routes_sol"),
)
def test_a_flag_is_a_bool(field: str) -> None:
    _expect(field, **_request(**{field: 1}))


def test_positional_arguments_are_refused() -> None:
    with pytest.raises(TypeError):
        check_plugin_envelope_shape("request", "r2")
