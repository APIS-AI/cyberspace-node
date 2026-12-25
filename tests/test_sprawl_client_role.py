import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_client_role import (
    ObservationError,
    check_client_role,
)


def _valid(**overrides):
    payload = {
        "role": "client",
        "shape": ("node", "thin_client", "inbox", "runtime"),
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_client_role(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    expected = {
        "kind": "client_role",
        "readable": True,
        "stored": False,
        "is_world": False,
        "kernel_dm": False,
    }
    assert check_client_role(**_valid()) == expected
    assert check_client_role(**_valid(role="adapter")) == expected
    assert check_client_role(
        **_valid(shape=["node", "thin_client", "inbox", "runtime"])
    ) == expected


def test_one_renderer():
    _expect("one_renderer", assumes_one_renderer=True)


def test_one_media():
    _expect("one_media", assumes_one_media=True)


def test_one_world():
    _expect("one_world", assumes_one_world=True)


def test_one_economy():
    _expect("one_economy", assumes_one_economy=True)


def test_one_object():
    _expect("one_object", assumes_one_object=True)


def test_kernel_dm():
    _expect("kernel_dm", dm_kernel=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_includes_private_key():
    _expect("includes_private_key", includes_private_key=True)


def test_dishonest_claim():
    flags = (
        "assumes_one_renderer",
        "assumes_one_media",
        "assumes_one_world",
        "assumes_one_economy",
        "assumes_one_object",
        "dm_kernel",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "includes_private_key",
    )
    for flag in flags:
        _expect("dishonest_claim", **{flag: 1})


def test_bad_role():
    for role in ("noderunner", "world", "", None, "node"):
        _expect("bad_role", role=role)


def test_bad_shape():
    _expect("bad_shape", shape=("runtime", "inbox", "thin_client", "node"))
    _expect("bad_shape", shape=("node", "thin_client", "inbox"))
    _expect("bad_shape", shape=("node", "thin_client", "inbox", "runtime", "extra"))
    _expect("bad_shape", shape="node")
    _expect("bad_shape", shape=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_client_role("client", ("node", "thin_client", "inbox", "runtime"))
