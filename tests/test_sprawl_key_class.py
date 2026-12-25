"""Key class observation tests."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_key_class import ObservationError, check_key_class


def _accepted(key_class):
    return {
        "kind": "key_class",
        "readable": True,
        "stored": False,
        "key_class": key_class,
        "separate": True,
        "commerce_is_balance": False,
    }


def _code(**kwargs):
    with pytest.raises(ObservationError) as caught:
        check_key_class(**kwargs)
    return caught.value.code


def test_accept_identity():
    result = check_key_class(key_class="identity")
    assert result == _accepted("identity")
    assert result["kind"] == "key_class"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["key_class"] == "identity"
    assert result["separate"] is True
    assert result["commerce_is_balance"] is False


def test_accept_authority_not_used_as_identity():
    result = check_key_class(key_class="authority", used_as_identity=False)
    assert result == _accepted("authority")
    assert result["commerce_is_balance"] is False
    assert result["separate"] is True


@pytest.mark.parametrize(
    "service_kind",
    ["relay", "plugin_signing", "commerce", "recovery"],
)
def test_accept_service_kind(service_kind):
    result = check_key_class(key_class="service", service_kind=service_kind)
    assert result == _accepted("service")
    assert result["commerce_is_balance"] is False
    assert result["stored"] is False
    assert result["separate"] is True


def test_holds_sol():
    assert _code(key_class="identity", holds_sol=True) == "holds_sol"


def test_writes_balance():
    assert _code(key_class="identity", writes_balance=True) == "writes_balance"


def test_routes_sol():
    assert _code(key_class="service", service_kind="relay", routes_sol=True) == "routes_sol"


def test_dishonest_claim():
    assert _code(key_class="identity", holds_sol=None) == "dishonest_claim"
    assert _code(key_class="identity", writes_balance=1) == "dishonest_claim"
    assert _code(key_class="identity", routes_sol="yes") == "dishonest_claim"
    assert _code(key_class="authority", holds_sol=0) == "dishonest_claim"


def test_bad_class():
    assert _code(key_class="balance") == "bad_class"
    assert _code(key_class="") == "bad_class"
    assert _code(key_class=None) == "bad_class"


def test_mixed_into_identity():
    assert _code(key_class="identity", mixed_into_identity=True) == "mixed_into_identity"
    assert (
        _code(key_class="service", service_kind="commerce", mixed_into_identity=True)
        == "mixed_into_identity"
    )
    assert _code(key_class="authority", mixed_into_identity=True) == "mixed_into_identity"


def test_authority_as_identity():
    assert _code(key_class="authority", used_as_identity=True) == "authority_as_identity"


def test_bad_service_kind():
    assert _code(key_class="service") == "bad_service"
    assert _code(key_class="service", service_kind=None) == "bad_service"
    assert _code(key_class="service", service_kind="balance") == "bad_service"
    assert _code(key_class="service", service_kind="") == "bad_service"


def test_bad_service_on_identity_or_authority():
    assert _code(key_class="identity", service_kind="relay") == "bad_service"
    assert _code(key_class="authority", service_kind="commerce") == "bad_service"
    assert (
        _code(key_class="authority", service_kind="recovery", used_as_identity=False)
        == "bad_service"
    )


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_key_class("identity")
