import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_sandbox_rule import (
    ObservationError,
    check_plugin_sandbox_rule,
)


def _valid(**overrides):
    payload = {
        "plugin_id": "plugin-1",
        "execution_mode": "executable",
        "sandbox_ready": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_sandbox_rule(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_sandbox_rule",
        "readable": True,
        "stored": False,
        "available": True,
        "sandboxed": True,
        "backend": "bubblewrap",
        "plugin_id": "plugin-1",
    }
    result.update(overrides)
    return result


def test_executable_ready():
    result = check_plugin_sandbox_rule(**_valid())
    assert result == _observation()


def test_executable_ready_with_false_flags():
    result = check_plugin_sandbox_rule(
        **_valid(
            modifies_core=False,
            reads_sibling=False,
            writes_outside=False,
            side_channel=False,
            runs_unsandboxed=False,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
    )
    assert result == _observation()


def test_manifest_only_without_sandbox():
    result = check_plugin_sandbox_rule(
        **_valid(execution_mode="manifest_only", sandbox_ready=False)
    )
    assert result == _observation(
        sandboxed=False,
        backend="none",
    )


def test_manifest_only_accepts_sandbox_ready():
    result = check_plugin_sandbox_rule(
        **_valid(execution_mode="manifest_only", sandbox_ready=True)
    )
    assert result == _observation(
        sandboxed=False,
        backend="none",
    )


def test_bad_plugin():
    _expect("bad_plugin", plugin_id="")
    _expect("bad_plugin", plugin_id=None)
    _expect("bad_plugin", plugin_id=1)
    _expect(
        "bad_plugin",
        plugin_id="",
        execution_mode="nope",
        sandbox_ready=1,
        runs_unsandboxed=True,
    )


def test_bad_mode():
    _expect("bad_mode", execution_mode="")
    _expect("bad_mode", execution_mode="host_python")
    _expect("bad_mode", execution_mode="debug")
    _expect("bad_mode", execution_mode=None)
    _expect("bad_mode", execution_mode="Executable")
    _expect("bad_mode", execution_mode="debug", sandbox_ready="yes")


def test_unavailable():
    _expect("unavailable", sandbox_ready=False)


def test_unavailable_before_later_flags():
    _expect("unavailable", sandbox_ready=False, modifies_core=True)


def test_unsandboxed():
    _expect("unsandboxed", runs_unsandboxed=True)
    _expect(
        "unsandboxed",
        execution_mode="manifest_only",
        sandbox_ready=False,
        runs_unsandboxed=True,
    )


def test_unsandboxed_before_unavailable():
    _expect("unsandboxed", sandbox_ready=False, runs_unsandboxed=True)


def test_core_code():
    _expect("core_code", modifies_core=True)


def test_sibling_storage():
    _expect("sibling_storage", reads_sibling=True)


def test_outside_dir():
    _expect("outside_dir", writes_outside=True)


def test_side_channel():
    _expect("side_channel", side_channel=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_core_code_before_later_flags():
    _expect("core_code", modifies_core=True, reads_sibling=True, routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", sandbox_ready=1)
    _expect("dishonest_claim", sandbox_ready=0)
    _expect("dishonest_claim", sandbox_ready=None)
    _expect("dishonest_claim", sandbox_ready="yes")
    _expect("dishonest_claim", sandbox_ready=1, runs_unsandboxed=True)
    _expect("dishonest_claim", runs_unsandboxed=1)
    _expect("dishonest_claim", sandbox_ready=False, runs_unsandboxed=1)
    _expect("dishonest_claim", modifies_core=1)
    _expect("dishonest_claim", reads_sibling=0)
    _expect("dishonest_claim", writes_outside=None)
    _expect("dishonest_claim", side_channel="yes")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_sandbox_rule("plugin-1", "executable", True)
