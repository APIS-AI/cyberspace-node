import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_nonloss import (
    ObservationError,
    check_vault_nonloss,
)


def _valid(**overrides):
    payload = {
        "subject_id": "subject-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_nonloss(**_valid(**overrides))
    assert caught.value.code == code


def test_accept_user_chooses():
    result = check_vault_nonloss(**_valid(user_chooses=True))
    assert result == {
        "kind": "vault_nonloss",
        "readable": True,
        "stored": False,
        "portable": True,
        "apis_hosts_all": False,
        "subject_id": "subject-1",
    }


def test_accept_self_host_without_user_chooses():
    result = check_vault_nonloss(**_valid(self_host=True, user_chooses=False))
    assert result == {
        "kind": "vault_nonloss",
        "readable": True,
        "stored": False,
        "portable": True,
        "apis_hosts_all": False,
        "subject_id": "subject-1",
    }


def test_bad_subject():
    _expect("bad_subject", subject_id="")


def test_not_exportable():
    _expect("not_exportable", exportable=False)


def test_world_only():
    _expect("world_only", world_only=True)


def test_trap_migration():
    _expect("trap_migration", trap_migration=True)


def test_apis_mandatory():
    _expect("apis_mandatory", apis_mandatory=True)


def test_no_choice():
    _expect("no_choice", self_host=False, user_chooses=False)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", exportable=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_nonloss("subject-1")
