"""Private key rule observation tests."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_private_key_rule import ObservationError, check_private_key_rule


_ACCEPT = {
    "kind": "private_key_rule",
    "readable": True,
    "stored": False,
    "local_only": True,
    "registry_has_private": False,
}


def _code(**kwargs):
    with pytest.raises(ObservationError) as caught:
        check_private_key_rule(**kwargs)
    return caught.value.code


def test_accept_local_client_only():
    result = check_private_key_rule(holder="local_client")
    assert result == _ACCEPT
    assert result["kind"] == "private_key_rule"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["local_only"] is True
    assert result["registry_has_private"] is False


def test_holds_sol():
    assert _code(holder="local_client", holds_sol=True) == "holds_sol"


def test_writes_balance():
    assert _code(holder="local_client", writes_balance=True) == "writes_balance"


def test_routes_sol():
    assert _code(holder="local_client", routes_sol=True) == "routes_sol"


def test_dishonest_claim_holds_sol_none():
    assert _code(holder="local_client", holds_sol=None) == "dishonest_claim"


def test_not_local():
    assert _code(holder="node") == "not_local"


@pytest.mark.parametrize(
    ("uploaded_to", "code"),
    [
        ("registry", "uploaded_registry"),
        ("node", "uploaded_node"),
        ("room", "uploaded_room"),
        ("klaw", "uploaded_klaw"),
        ("elsewhere", "uploaded"),
    ],
)
def test_uploaded_to(uploaded_to, code):
    assert _code(holder="local_client", uploaded_to=uploaded_to) == code


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_private_key_rule("local_client")
