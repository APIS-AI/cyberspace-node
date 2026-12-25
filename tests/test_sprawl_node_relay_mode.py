"""Node relay mode is an observation. It stores nothing and accepts no connection."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_relay_mode import ObservationError, check_node_relay_mode


def _policy(mode: str) -> dict[str, object]:
    table = {
        "direct_allowed": (True, True, False),
        "relay_preferred": (True, True, True),
        "relay_only": (False, True, True),
    }
    accepts_direct, accepts_relayed, prefer_relay = table[mode]
    return {
        "kind": "node_relay_mode",
        "readable": True,
        "stored": False,
        "mode": mode,
        "accepts_direct": accepts_direct,
        "accepts_relayed": accepts_relayed,
        "prefer_relay": prefer_relay,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def _refuses(code: str, **kwargs: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_node_relay_mode(**kwargs)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_direct_allowed() -> None:
    seen = check_node_relay_mode(mode="direct_allowed", node_id="node-1")
    assert seen == _policy("direct_allowed")
    direct = check_node_relay_mode(
        mode="direct_allowed",
        node_id="node-1",
        ingress="direct",
    )
    assert direct == _policy("direct_allowed")
    assert direct["prefer_relay"] is False
    relayed = check_node_relay_mode(
        mode="direct_allowed",
        node_id="node-1",
        ingress="relayed",
        accepts_direct=True,
        accepts_relayed=True,
    )
    assert relayed["accepts_direct"] is True
    assert relayed["accepts_relayed"] is True


def test_relay_preferred_still_accepts_direct() -> None:
    seen = check_node_relay_mode(
        mode="relay_preferred",
        node_id="node-1",
        ingress="direct",
    )
    assert seen == _policy("relay_preferred")
    assert seen["prefer_relay"] is True
    assert seen["accepts_direct"] is True
    assert seen["accepts_relayed"] is True
    assert seen["readable"] is True
    assert seen["stored"] is False


def test_relay_only() -> None:
    seen = check_node_relay_mode(
        mode="relay_only",
        node_id="node-1",
        ingress="relayed",
        forwarding_metadata=True,
    )
    assert seen == _policy("relay_only")
    bare = check_node_relay_mode(mode="relay_only", node_id="hub")
    assert bare["mode"] == "relay_only"
    assert bare["accepts_direct"] is False
    assert bare["accepts_relayed"] is True
    assert bare["prefer_relay"] is True
    assert bare["kind"] == "node_relay_mode"


def test_relay_only_rejects_direct_ingress() -> None:
    _refuses(
        "direct_rejected",
        mode="relay_only",
        node_id="node-1",
        ingress="direct",
    )
    _refuses(
        "direct_rejected",
        mode="relay_only",
        node_id="node-1",
        ingress="direct",
        forwarding_metadata=True,
    )


def test_relay_only_relayed_ingress_requires_metadata() -> None:
    _refuses(
        "metadata_missing",
        mode="relay_only",
        node_id="node-1",
        ingress="relayed",
    )
    _refuses(
        "metadata_missing",
        mode="relay_only",
        node_id="node-1",
        ingress="relayed",
        forwarding_metadata=False,
    )


def test_dishonest_flags() -> None:
    _refuses(
        "dishonest_mode",
        mode="direct_allowed",
        node_id="node-1",
        accepts_direct=False,
    )
    _refuses(
        "dishonest_mode",
        mode="relay_preferred",
        node_id="node-1",
        accepts_relayed=False,
    )
    _refuses(
        "dishonest_mode",
        mode="relay_only",
        node_id="node-1",
        accepts_direct=True,
    )
    honest = check_node_relay_mode(
        mode="direct_allowed",
        node_id="node-1",
        accepts_direct=True,
        accepts_relayed=True,
    )
    assert honest == _policy("direct_allowed")


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flags(flag: str) -> None:
    _refuses(flag, mode="relay_preferred", node_id="node-1", **{flag: True})
    quiet = check_node_relay_mode(
        mode="relay_preferred",
        node_id="node-1",
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert quiet["holds_sol"] is False
    assert quiet["writes_balance"] is False
    assert quiet["routes_sol"] is False


def test_positional_call_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_node_relay_mode("direct_allowed", "node-1")  # type: ignore[misc]


def test_bad_mode_and_missing_node_id() -> None:
    _refuses("bad_mode", mode="open", node_id="node-1")
    _refuses("bad_mode", mode="", node_id="node-1")
    _refuses("field_missing", mode="direct_allowed", node_id="")
    _refuses("field_missing", mode="relay_only", node_id=None)
