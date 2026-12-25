import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_envelope import (
    ObservationError,
    check_plugin_envelope,
)


def _valid(**overrides):
    payload = {
        "envelope_type": "request",
        "correlation": "uuid",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_envelope(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_envelope",
        "readable": True,
        "stored": False,
        "async_safe": True,
        "ghosting": False,
        "body_stored": False,
        "envelope_type": "request",
    }
    result.update(overrides)
    return result


def test_request():
    result = check_plugin_envelope(**_valid())
    assert result == _observation()
    assert "uuid" not in result.values()


def test_response():
    result = check_plugin_envelope(
        **_valid(envelope_type="response", correlation="resp-1")
    )
    assert result == _observation(envelope_type="response")
    assert "resp-1" not in result.values()


def test_event():
    result = check_plugin_envelope(
        **_valid(envelope_type="event", correlation="evt-1")
    )
    assert result == _observation(envelope_type="event")
    assert "evt-1" not in result.values()


def test_explicit_safe_flags():
    result = check_plugin_envelope(
        envelope_type="event",
        correlation="e",
        opaque_body=True,
        predicts_ghost=False,
        dumps_body=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _observation(envelope_type="event")
    assert set(result) == {
        "kind",
        "readable",
        "stored",
        "async_safe",
        "ghosting",
        "body_stored",
        "envelope_type",
    }


def test_keyword_only():
    with pytest.raises(TypeError):
        check_plugin_envelope("request", "uuid")


def test_body_is_not_a_parameter():
    with pytest.raises(TypeError):
        check_plugin_envelope(
            envelope_type="request",
            correlation="uuid",
            body="secret",
        )


@pytest.mark.parametrize(
    "envelope_type",
    ["", "notice", "Request", "EVENT", None, 1, b"request"],
)
def test_bad_type(envelope_type):
    _expect("bad_type", envelope_type=envelope_type)


@pytest.mark.parametrize("correlation", ["", None, 1, b"uuid", [], {}])
def test_bad_correlation(correlation):
    _expect("bad_correlation", correlation=correlation)


def test_bad_type_before_bad_correlation():
    _expect("bad_type", envelope_type="nope", correlation="")


def test_whitespace_correlation_is_nonempty():
    result = check_plugin_envelope(**_valid(correlation=" "))
    assert result == _observation()


def test_body_exposed():
    _expect("body_exposed", opaque_body=False)


def test_not_required_when_predicts_ghost():
    _expect("not_required", predicts_ghost=True)


def test_body_dump():
    _expect("body_dump", dumps_body=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "flag",
    [
        "opaque_body",
        "predicts_ghost",
        "dumps_body",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ],
)
@pytest.mark.parametrize("value", [1, 0, "true", "false", None, "yes"])
def test_dishonest_claim(flag, value):
    _expect("dishonest_claim", **{flag: value})


def test_dishonest_claim_before_later_refusal():
    _expect(
        "dishonest_claim",
        predicts_ghost=1,
        dumps_body=True,
        holds_sol=True,
    )


def test_body_exposed_before_later_refusal():
    _expect("body_exposed", opaque_body=False, predicts_ghost=True)


def test_not_required_before_body_dump():
    _expect("not_required", predicts_ghost=True, dumps_body=True)


def test_body_dump_before_sol():
    _expect("body_dump", dumps_body=True, holds_sol=True)


def test_holds_sol_before_writes_balance():
    _expect(
        "holds_sol",
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )


def test_writes_balance_before_routes_sol():
    _expect("writes_balance", writes_balance=True, routes_sol=True)
