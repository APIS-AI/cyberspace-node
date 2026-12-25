"""Relay privacy observation tests."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_relay_privacy import ObservationError, check_relay_privacy


def _direct(**overrides):
    claim = {
        "mode": "direct",
        "node_sees_client_ip": True,
        "node_sees_relay_ip": False,
        "relay_sees_client_ip": False,
        "relay_sees_destination": False,
        "relay_sees_plaintext": False,
        "relay_sees_identity_id": False,
        "claims_anonymity_from_relay": False,
        "token_in_hot_path": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return claim


def _single(**overrides):
    claim = {
        "mode": "single_hop",
        "node_sees_client_ip": False,
        "node_sees_relay_ip": True,
        "relay_sees_client_ip": True,
        "relay_sees_destination": True,
        "relay_sees_plaintext": False,
        "relay_sees_identity_id": False,
        "claims_anonymity_from_relay": False,
        "token_in_hot_path": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return claim


def _blind(**overrides):
    claim = _single(
        mode="blind_single_hop",
        relay_sees_identity_id=False,
        relay_sees_session_id=True,
    )
    claim.update(overrides)
    return claim


def _expect(result, mode, privacy_from_node):
    assert result == {
        "kind": "relay_privacy",
        "readable": True,
        "stored": False,
        "mode": mode,
        "privacy_from_node": privacy_from_node,
        "anonymity_from_relay": False,
    }


def _code(claim):
    with pytest.raises(ObservationError) as caught:
        check_relay_privacy(**claim)
    return caught.value.code


def test_direct_is_not_private_from_the_node():
    result = check_relay_privacy(**_direct())
    _expect(result, "direct", False)


def test_single_hop_is_privacy_from_the_node_not_anonymity():
    hidden = check_relay_privacy(**_single(relay_sees_identity_id=False))
    seen = check_relay_privacy(**_single(relay_sees_identity_id=True))
    _expect(hidden, "single_hop", True)
    _expect(seen, "single_hop", True)


def test_blind_single_hop_hides_identity_and_keeps_transport_visible():
    result = check_relay_privacy(**_blind())
    _expect(result, "blind_single_hop", True)


def test_repeat_observations_are_not_stored():
    first = check_relay_privacy(**_direct())
    second = check_relay_privacy(**_blind())
    assert first["stored"] is False
    assert second["stored"] is False
    assert first["mode"] == "direct"
    assert second["mode"] == "blind_single_hop"


@pytest.mark.parametrize(
    "mode",
    ["multi_hop", "onion", "mixnet", "graph_hiding", "onion_routing"],
)
def test_deferred_mode(mode):
    assert _code(_direct(mode=mode)) == "deferred_mode"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_sees_client_ip": False},
        {"node_sees_relay_ip": True},
        {"relay_sees_client_ip": True},
        {"relay_sees_destination": True},
        {"relay_sees_identity_id": True},
        {"claims_anonymity_from_relay": True},
    ],
)
def test_direct_dishonest_claim(overrides):
    assert _code(_direct(**overrides)) == "dishonest_claim"


def test_single_hop_dishonest_claim():
    assert _code(_single(claims_anonymity_from_relay=True)) == "dishonest_claim"
    assert _code(_single(node_sees_client_ip=True)) == "dishonest_claim"
    assert _code(_single(node_sees_relay_ip=False)) == "dishonest_claim"
    assert _code(_single(relay_sees_client_ip=False)) == "dishonest_claim"
    assert _code(_single(relay_sees_destination=False)) == "dishonest_claim"
    assert _code(_single(relay_sees_identity_id=1)) == "dishonest_claim"


def test_blind_dishonest_claim():
    assert _code(_blind(relay_sees_identity_id=True)) == "dishonest_claim"
    assert _code(_blind(relay_sees_session_id=False)) == "dishonest_claim"
    assert _code(_blind(relay_sees_client_ip=False)) == "dishonest_claim"
    assert _code(_blind(relay_sees_destination=False)) == "dishonest_claim"
    assert _code(_blind(node_sees_client_ip=True)) == "dishonest_claim"
    assert _code(_blind(claims_anonymity_from_relay=True)) == "dishonest_claim"


@pytest.mark.parametrize("builder", [_direct, _single, _blind])
def test_plaintext(builder):
    assert _code(builder(relay_sees_plaintext=True)) == "plaintext"


def test_token_hot_path():
    assert _code(_direct(token_in_hot_path=True)) == "token_hot_path"
    assert _code(_blind(token_in_hot_path=True)) == "token_hot_path"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flags(flag):
    assert _code(_single(**{flag: True})) == flag
    assert _code(_direct(**{flag: True})) == flag


@pytest.mark.parametrize("mode", [None, "", "   ", "\n"])
def test_bad_mode_values(mode):
    assert _code(_direct(mode=mode)) == "bad_mode"


def test_missing_mode():
    claim = _direct()
    del claim["mode"]
    assert _code(claim) == "bad_mode"


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_relay_privacy(
            "direct",
            True,
            False,
            False,
            False,
            False,
            False,
            False,
        )


def test_module_does_not_import_runtime_solana_or_network():
    source = Path(__file__).resolve().parents[1].joinpath("sprawl_relay_privacy.py").read_text()
    tree = ast.parse(source)
    imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert imports == []
    assert "ObservationError" in source
    assert "def check_relay_privacy(" in source
