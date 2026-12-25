import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_context import (
    ObservationError,
    check_plugin_host_context,
)


def _valid(**overrides):
    payload = {
        "plugin_id": "room-bouncer",
        "plugin_version": "1.0.0",
        "execution_mode": "executable",
        "trust_tier": "local_dev",
        "sandbox_backend": "bubblewrap",
        "sandbox_status": "operational",
        "data_dir": "/var/lib/sprawl/plugins/installed/room-bouncer/data",
        "state_db_path": (
            "/var/lib/sprawl/plugins/installed/room-bouncer/data/state.sqlite"
        ),
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_context(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_host_context",
        "readable": True,
        "stored": False,
        "authority": False,
        "plugin_id": "room-bouncer",
        "execution_mode": "executable",
        "trust_tier": "local_dev",
    }
    result.update(overrides)
    return result


def test_executable_accepted():
    result = check_plugin_host_context(**_valid())
    assert result == _observation()
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["authority"] is False
    assert "data_dir" not in result
    assert "state_db_path" not in result
    assert "session_id" not in result
    assert "private_key" not in result


@pytest.mark.parametrize("trust_tier", ["local_dev", "self_hosted", "distributable"])
def test_executable_trust_tiers(trust_tier):
    result = check_plugin_host_context(**_valid(trust_tier=trust_tier))
    assert result == _observation(trust_tier=trust_tier)


def test_executable_trailing_data_slash():
    result = check_plugin_host_context(
        **_valid(
            data_dir="/var/lib/sprawl/plugins/installed/room-bouncer/data/",
        )
    )
    assert result == _observation()


@pytest.mark.parametrize("sandbox_status", ["operational", "unavailable"])
@pytest.mark.parametrize("trust_tier", ["local_dev", "self_hosted", "distributable"])
def test_manifest_only_accepted(sandbox_status, trust_tier):
    result = check_plugin_host_context(
        **_valid(
            execution_mode="manifest_only",
            trust_tier=trust_tier,
            sandbox_backend="none",
            sandbox_status=sandbox_status,
        )
    )
    assert result == _observation(
        execution_mode="manifest_only",
        trust_tier=trust_tier,
    )


def test_bad_plugin():
    _expect("bad_plugin", plugin_id="")
    _expect("bad_plugin", plugin_id=None)
    _expect("bad_plugin", plugin_id=1)


def test_bad_version():
    _expect("bad_version", plugin_version="")
    _expect("bad_version", plugin_version=None)
    _expect("bad_version", plugin_version=1)


def test_bad_dir_empty():
    _expect("bad_dir", data_dir="")
    _expect("bad_dir", data_dir=None)
    _expect("bad_dir", data_dir=1)


def test_bad_dir_shape():
    _expect("bad_dir", data_dir="/var/lib/sprawl/room-bouncer/data")
    _expect(
        "bad_dir",
        data_dir="/var/lib/sprawl/plugins/installed/room-bouncer/cache",
    )
    _expect(
        "bad_dir",
        data_dir="/var/lib/sprawl/plugins/installed/sibling-plugin/data",
    )


def test_bad_db_empty():
    _expect("bad_db", state_db_path="")
    _expect("bad_db", state_db_path=None)
    _expect("bad_db", state_db_path=1)


def test_bad_db_shape():
    _expect(
        "bad_db",
        state_db_path="/var/lib/sprawl/plugins/installed/other/data/state.sqlite",
    )
    _expect(
        "bad_db",
        state_db_path=(
            "/var/lib/sprawl/plugins/installed/room-bouncer/data/state.db"
        ),
    )
    _expect(
        "bad_db",
        state_db_path=(
            "/var/lib/sprawl/plugins/installed/room-bouncer/data/state.sqlite.bak"
        ),
    )


def test_bad_mode():
    _expect("bad_mode", execution_mode="")
    _expect("bad_mode", execution_mode=None)
    _expect("bad_mode", execution_mode="subprocess_json_pipe")
    _expect("bad_mode", execution_mode="executable ")


def test_bad_tier():
    _expect("bad_tier", trust_tier="")
    _expect("bad_tier", trust_tier=None)
    _expect("bad_tier", trust_tier="public")
    _expect("bad_tier", trust_tier="local-dev")


def test_bad_sandbox():
    _expect("bad_sandbox", sandbox_status="")
    _expect("bad_sandbox", sandbox_status=None)
    _expect("bad_sandbox", sandbox_status="available")
    _expect("bad_sandbox", sandbox_status="missing")


def test_executable_unavailable():
    _expect("unavailable", sandbox_backend="none")
    _expect("unavailable", sandbox_backend="bwrap")
    _expect("unavailable", sandbox_backend="")
    _expect("unavailable", sandbox_backend=None)
    _expect("unavailable", sandbox_status="unavailable")
    _expect(
        "unavailable",
        sandbox_backend="none",
        sandbox_status="unavailable",
    )


def test_manifest_only_requires_backend_none():
    _expect(
        "unavailable",
        execution_mode="manifest_only",
        sandbox_backend="bubblewrap",
    )
    _expect(
        "unavailable",
        execution_mode="manifest_only",
        sandbox_backend="",
    )
    _expect(
        "unavailable",
        execution_mode="manifest_only",
        sandbox_backend=None,
        sandbox_status="unavailable",
    )


def test_core_dir():
    _expect(
        "core_dir",
        data_dir="/var/lib/sprawl/core/plugins/installed/room-bouncer/data",
    )
    _expect("core_dir", data_dir="/var/lib/sprawl/core/")


def test_core_db():
    _expect("core_db", state_db_path="/var/lib/sprawl/node.sqlite")
    _expect(
        "core_db",
        state_db_path="/var/lib/node.sqlite/room-bouncer/state.sqlite",
    )


def test_session_leak():
    _expect("session_leak", leaks_session=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", leaks_session=1)
    _expect("dishonest_claim", leaks_session=None)
    _expect("dishonest_claim", leaks_session="yes")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", holds_sol=0)
    _expect("dishonest_claim", holds_sol=None)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol=0)
    _expect("dishonest_claim", routes_sol=None)


def test_bad_plugin_before_later_fields():
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_context(
            plugin_id="",
            plugin_version="",
            execution_mode="nope",
            trust_tier="",
            sandbox_backend="",
            sandbox_status="",
            data_dir="",
            state_db_path="",
            leaks_session=True,
            holds_sol=True,
        )
    assert caught.value.code == "bad_plugin"


def test_session_leak_before_sol_flags():
    _expect("session_leak", leaks_session=True, holds_sol=True, routes_sol=True)


def test_dishonest_before_sol_flag():
    _expect("dishonest_claim", leaks_session=1, holds_sol=True)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_host_context(
            "room-bouncer",
            "1.0.0",
            "executable",
            "local_dev",
            "bubblewrap",
            "operational",
            "/var/lib/sprawl/plugins/installed/room-bouncer/data",
            "/var/lib/sprawl/plugins/installed/room-bouncer/data/state.sqlite",
        )
