import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_role import ObservationError, check_alh_role

_ACCEPT = {
    "kind": "alh_role",
    "readable": True,
    "stored": False,
    "execution_contract": True,
    "world_engine": False,
    "marketplace": False,
    "hardware_agnostic": True,
    "subject_id": "subject-1",
}


def test_acceptance_full_dict():
    assert check_alh_role(subject_id="subject-1") == _ACCEPT


def _expect(code, **kwargs):
    try:
        check_alh_role(subject_id="subject-1", **kwargs)
    except ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_bad_subject_empty():
    try:
        check_alh_role(subject_id="")
    except ObservationError as exc:
        assert exc.code == "bad_subject"
    else:
        raise AssertionError("bad_subject")


def test_bad_subject_non_str():
    try:
        check_alh_role(subject_id=None)
    except ObservationError as exc:
        assert exc.code == "bad_subject"
    else:
        raise AssertionError("bad_subject")


def test_refuse_world_engine():
    _expect("world_engine", world_engine=True)


def test_refuse_marketplace():
    _expect("marketplace", marketplace=True)


def test_refuse_hardware_locked():
    _expect("hardware_locked", hardware_locked=True)


def test_refuse_outside_contract():
    _expect("outside_contract", outside_contract=True)


def test_refuse_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_refuse_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_refuse_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim_non_bool():
    _expect("dishonest_claim", world_engine=1)


def test_positional_call_raises_type_error():
    try:
        check_alh_role("subject-1")
    except TypeError:
        return
    raise AssertionError("TypeError")
