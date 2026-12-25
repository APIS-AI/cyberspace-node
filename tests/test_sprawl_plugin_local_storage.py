import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_local_storage import (
    ObservationError,
    check_plugin_local_storage,
)


def _valid(**overrides):
    payload = {
        "plugin_id": "room-bouncer",
        "data_dir": "/var/lib/sprawl/plugins/installed/room-bouncer/data",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_local_storage(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_local_storage",
        "readable": True,
        "stored": False,
        "isolated": True,
        "authority": False,
        "data_env": "SPRAWL_PLUGIN_DATA_DIR",
        "db_env": "SPRAWL_PLUGIN_STATE_DB_PATH",
        "plugin_id": "room-bouncer",
    }
    result.update(overrides)
    return result


def test_accepted():
    result = check_plugin_local_storage(**_valid())
    assert result == _observation()


def test_accepted_explicit_flags_and_trailing_slash():
    result = check_plugin_local_storage(
        **_valid(
            data_dir="/var/lib/sprawl/plugins/installed/room-bouncer/data/",
            owns_schema=True,
            core_table=False,
            sibling_read=False,
            canonical_history=False,
            upgrade_specified=False,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
    )
    assert result == _observation()


def test_bad_plugin():
    _expect("bad_plugin", plugin_id="")
    _expect("bad_plugin", plugin_id=None)
    _expect("bad_plugin", plugin_id=1)


def test_bad_dir():
    _expect("bad_dir", data_dir=None)
    _expect("bad_dir", data_dir="")
    _expect("bad_dir", data_dir=1)
    _expect("bad_dir", data_dir="/var/lib/sprawl/core/state.sqlite")
    _expect(
        "bad_dir",
        data_dir="/var/lib/sprawl/plugins/installed/room-bouncer/cache",
    )


def test_sibling_path():
    _expect(
        "bad_dir",
        data_dir="/var/lib/sprawl/plugins/installed/sibling-plugin/data",
    )


def test_host_schema():
    _expect("host_schema", owns_schema=False)


def test_core_table():
    _expect("core_table", core_table=True)


def test_sibling_storage():
    _expect("sibling_storage", sibling_read=True)


def test_canonical_history():
    _expect("canonical_history", canonical_history=True)


def test_deferred_upgrade():
    _expect("deferred", upgrade_specified=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", owns_schema=1)
    _expect("dishonest_claim", owns_schema=None)
    _expect("dishonest_claim", owns_schema="yes")
    _expect("dishonest_claim", core_table=1)
    _expect("dishonest_claim", core_table=None)
    _expect("dishonest_claim", sibling_read=0)
    _expect("dishonest_claim", sibling_read="yes")
    _expect("dishonest_claim", canonical_history=1)
    _expect("dishonest_claim", canonical_history=None)
    _expect("dishonest_claim", upgrade_specified=0)
    _expect("dishonest_claim", upgrade_specified="yes")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)


def test_bad_plugin_before_dir():
    with pytest.raises(ObservationError) as caught:
        check_plugin_local_storage(plugin_id="", data_dir=None)
    assert caught.value.code == "bad_plugin"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_local_storage("room-bouncer", "/plugins/installed/room-bouncer/data")
