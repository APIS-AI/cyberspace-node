"""IP retention observation tests."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_ip_retention import ObservationError, check_ip_retention


def _direct(**overrides):
    claim = {
        "mode": "direct",
        "node_sees_client_ip": True,
        "node_sees_relay_ip": False,
        "relay_sees_client_ip": False,
        "claims_anonymity_from_relay": False,
        "long_lived_history": False,
        "permanent_dossier": False,
        "blind_hides_identity": None,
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
        "claims_anonymity_from_relay": False,
        "long_lived_history": False,
        "permanent_dossier": False,
        "blind_hides_identity": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return claim


def _expect(result, mode):
    assert result == {
        "kind": "ip_retention",
        "readable": True,
        "stored": False,
        "mode": mode,
        "short_lived": True,
        "anonymity_from_relay": False,
    }


def _code(claim):
    with pytest.raises(ObservationError) as caught:
        check_ip_retention(**claim)
    assert caught.value.code == str(caught.value)
    return caught.value.code


def test_direct():
    result = check_ip_retention(**_direct())
    _expect(result, "direct")


def test_single_hop():
    result = check_ip_retention(**_single())
    _expect(result, "single_hop")


def test_blind_single_hop():
    result = check_ip_retention(**_single(blind_hides_identity=True))
    _expect(result, "single_hop")


def test_repeat_observations_are_not_stored():
    first = check_ip_retention(**_direct())
    second = check_ip_retention(**_single(blind_hides_identity=True))
    assert first["stored"] is False
    assert second["stored"] is False
    assert first["mode"] == "direct"
    assert second["mode"] == "single_hop"
    assert second["anonymity_from_relay"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_sees_client_ip": False},
        {"node_sees_relay_ip": True},
        {"relay_sees_client_ip": True},
        {"claims_anonymity_from_relay": True},
        {"blind_hides_identity": True},
        {"blind_hides_identity": False},
        {"node_sees_client_ip": 1},
        {"claims_anonymity_from_relay": "no"},
    ],
)
def test_direct_dishonest_visibility(overrides):
    assert _code(_direct(**overrides)) == "dishonest_claim"


def test_single_hop_dishonest_visibility():
    assert _code(_single(node_sees_client_ip=True)) == "dishonest_claim"
    assert _code(_single(node_sees_relay_ip=False)) == "dishonest_claim"
    assert _code(_single(relay_sees_client_ip=False)) == "dishonest_claim"
    assert _code(_single(claims_anonymity_from_relay=True)) == "dishonest_claim"
    assert _code(_single(node_sees_relay_ip="yes")) == "dishonest_claim"
    assert _code(_single(blind_hides_identity="yes")) == "dishonest_claim"
    assert _code(_single(blind_hides_identity=1)) == "dishonest_claim"


def test_identity_exposed():
    assert _code(_single(blind_hides_identity=False)) == "identity_exposed"


def test_long_lived():
    assert _code(_direct(long_lived_history=True)) == "long_lived"
    assert _code(_single(long_lived_history=True)) == "long_lived"
    assert _code(_single(blind_hides_identity=True, long_lived_history=True)) == "long_lived"


def test_ip_dossier():
    assert _code(_direct(permanent_dossier=True)) == "ip_dossier"
    assert _code(_single(permanent_dossier=True)) == "ip_dossier"
    assert _code(_single(blind_hides_identity=True, permanent_dossier=True)) == "ip_dossier"


@pytest.mark.parametrize(
    "mode",
    ["", "   ", "multi_hop", "blind_single_hop", "onion", "mixnet"],
)
def test_deferred_mode(mode):
    assert _code(_direct(mode=mode)) == "deferred_mode"


@pytest.mark.parametrize("mode", [None, 1, True, b"direct"])
def test_bad_mode(mode):
    assert _code(_direct(mode=mode)) == "bad_mode"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_refusals(flag):
    assert _code(_direct(**{flag: True})) == flag
    assert _code(_single(**{flag: True})) == flag
    assert _code(_single(blind_hides_identity=True, **{flag: True})) == flag
    assert _code(_direct(**{flag: 1})) == "dishonest_claim"
    assert _code(_single(**{flag: "yes"})) == "dishonest_claim"
    assert _code(_single(**{flag: None})) == "dishonest_claim"


def test_history_flags_must_be_bool():
    assert _code(_direct(long_lived_history=1)) == "dishonest_claim"
    assert _code(_single(permanent_dossier="yes")) == "dishonest_claim"


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_ip_retention(
            "direct",
            True,
            False,
            False,
            False,
        )


def test_module_does_not_import():
    source = Path(__file__).resolve().parents[1].joinpath("sprawl_ip_retention.py").read_text()
    tree = ast.parse(source)
    imports = [
        node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert imports == []
    assert "ObservationError" in source
    assert "def check_ip_retention(" in source
