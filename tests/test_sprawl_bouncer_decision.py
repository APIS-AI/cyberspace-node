from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_decision as bouncer


def _call(**overrides):
    kwargs = {
        "identity_id": "ident-1",
        "room_id": "room-1",
        "on_denylist": False,
        "on_allowlist": False,
        "over_capacity": False,
        "default_mode": "deny",
    }
    kwargs.update(overrides)
    return bouncer.check_bouncer_decision(**kwargs)


def _expect(decision, reason, **overrides):
    seen = _call(**overrides)
    assert seen == {
        "kind": "bouncer_decision",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "decision": decision,
        "reason": reason,
        "identity_id": overrides.get("identity_id", "ident-1"),
        "room_id": overrides.get("room_id", "room-1"),
    }


def _refuses(code, **overrides):
    with pytest.raises(bouncer.ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_denylist_beats_allowlist():
    _expect(
        "deny",
        "denylist_match",
        on_denylist=True,
        on_allowlist=True,
        over_capacity=True,
        default_mode="allow",
    )


def test_allowlist():
    _expect(
        "allow",
        "allowlist_match",
        on_allowlist=True,
        over_capacity=True,
        default_mode="deny",
    )


def test_capacity():
    _expect(
        "deny",
        "capacity_limit_reached",
        over_capacity=True,
        default_mode="allow",
    )


def test_default_allow():
    _expect("allow", "default_allow", default_mode="allow")


def test_default_deny():
    _expect("deny", "default_deny")


def test_no_sandbox():
    _expect(
        "deny",
        "plugin_unavailable",
        sandbox_ready=False,
        on_denylist=True,
        on_allowlist=True,
        default_mode="allow",
    )


def test_no_permission():
    _expect(
        "deny",
        "permission_unavailable",
        permission_ready=False,
        on_denylist=True,
        on_allowlist=True,
        default_mode="allow",
    )


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("raw_traffic", "raw_traffic"),
        ("outside_storage", "outside_storage"),
        ("assumes_final", "not_final"),
        ("cross_node", "deferred"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ],
)
def test_every_refusal(flag, code):
    _refuses(code, **{flag: True}, sandbox_ready=False)


def test_refusal_order():
    _refuses(
        "raw_traffic",
        raw_traffic=True,
        outside_storage=True,
        assumes_final=True,
        cross_node=True,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _refuses(
        "outside_storage",
        outside_storage=True,
        assumes_final=True,
        cross_node=True,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _refuses(
        "not_final",
        assumes_final=True,
        cross_node=True,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _refuses(
        "deferred",
        cross_node=True,
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    _refuses("holds_sol", holds_sol=True, writes_balance=True, routes_sol=True)
    _refuses("writes_balance", writes_balance=True, routes_sol=True)
    _refuses("routes_sol", routes_sol=True)


def test_bad_identity_and_room():
    _refuses("bad_identity", identity_id="", room_id="", on_denylist=1)
    _refuses("bad_identity", identity_id=None)
    _refuses("bad_room", room_id="")
    _refuses("bad_room", room_id=None)


def test_dishonest_claim_and_bad_mode():
    _refuses("dishonest_claim", on_denylist=1)
    _refuses("dishonest_claim", on_allowlist="yes")
    _refuses("dishonest_claim", over_capacity=None)
    _refuses("dishonest_claim", sandbox_ready=0)
    _refuses("dishonest_claim", permission_ready="no")
    _refuses("bad_mode", default_mode="maybe", raw_traffic=True)
    _refuses("bad_mode", default_mode="")
