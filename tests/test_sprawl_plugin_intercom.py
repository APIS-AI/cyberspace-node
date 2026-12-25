"""Refusals and declared surfaces for plugin intercom observation."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_intercom import PluginIntercomError, check_plugin_intercom

_SURFACES = ("objects", "channels", "messages", "manifests", "controls")
_MODULE = Path(__file__).resolve().parents[1] / "src" / "sprawl_plugin_intercom.py"


def _ok(**overrides):
    kwargs = {
        "plugin_id": "alpha",
        "peer_plugin_id": "beta",
        "surface": "objects",
    }
    kwargs.update(overrides)
    return check_plugin_intercom(**kwargs)


def _refuse(code, **overrides):
    with pytest.raises(PluginIntercomError) as caught:
        _ok(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


@pytest.mark.parametrize("surface", _SURFACES)
def test_each_declared_engine_surface(surface):
    observed = _ok(surface=surface)
    assert observed == {
        "kind": "plugin_intercom",
        "readable": True,
        "stored": False,
        "kernel": False,
        "surface": surface,
        "plugin_id": "alpha",
        "peer_plugin_id": "beta",
    }


def test_same_plugin_id_is_bad_peer():
    _refuse("bad_peer", plugin_id="alpha", peer_plugin_id="alpha")


@pytest.mark.parametrize(
    ("plugin_id", "peer_plugin_id"),
    [
        ("", "beta"),
        ("alpha", ""),
        ("", ""),
        ("same", "same"),
        (None, "beta"),
        ("alpha", None),
        (1, "beta"),
        ("alpha", 2),
        (b"alpha", b"beta"),
        ("alpha", "alpha"),
    ],
)
def test_bad_peer(plugin_id, peer_plugin_id):
    _refuse("bad_peer", plugin_id=plugin_id, peer_plugin_id=peer_plugin_id)


@pytest.mark.parametrize(
    "surface",
    ["", "shared", "kernel", "pipes", None, "OBJECTS", "controls ", 1, "sqlite"],
)
def test_bad_surface_including_undeclared_promotion(surface):
    _refuse("bad_surface", surface=surface)


def test_sibling_sqlite():
    _refuse("sibling_sqlite", reads_sqlite=True)


def test_sibling_config():
    _refuse("sibling_config", reads_config=True)


def test_private_import():
    _refuse("private_import", imports_private=True)


def test_private_fs():
    _refuse("private_fs", private_fs=True)


@pytest.mark.parametrize(
    "flag",
    [
        "reads_sqlite",
        "reads_config",
        "imports_private",
        "private_fs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ],
)
@pytest.mark.parametrize("value", [None, 1, 0, "true", "false", [], {}])
def test_dishonest_claim(flag, value):
    _refuse("dishonest_claim", **{flag: value})


def test_sol_flags_true_do_not_route_or_store():
    observed = _ok(
        surface="messages",
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
    )
    assert observed["kind"] == "plugin_intercom"
    assert observed["readable"] is True
    assert observed["stored"] is False
    assert observed["kernel"] is False
    assert observed["surface"] == "messages"
    assert "holds_sol" not in observed
    assert "writes_balance" not in observed
    assert "routes_sol" not in observed


def test_keyword_only():
    with pytest.raises(TypeError):
        check_plugin_intercom("alpha", "beta", "objects")


def test_module_has_no_imports():
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        assert not isinstance(node, (ast.Import, ast.ImportFrom))
