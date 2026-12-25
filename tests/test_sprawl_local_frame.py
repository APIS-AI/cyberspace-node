import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_local_frame import ObservationError, check_local_frame


_SUBJECTS = (
    "room_bounds",
    "avatar",
    "object",
    "portal_anchor",
    "portal_shape",
    "boundary_attachment",
)


def _valid(**overrides):
    payload = {
        "subject_id": "subject-1",
        "subject": "avatar",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_local_frame(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(subject):
    return {
        "kind": "local_frame",
        "readable": True,
        "stored": False,
        "meters": True,
        "renderer": False,
        "subject_id": "subject-1",
        "subject": subject,
    }


@pytest.mark.parametrize("subject", _SUBJECTS)
def test_accept_each_subject(subject):
    result = check_local_frame(**_valid(subject=subject))
    assert result == _accepted(subject)
    assert "balance" not in result


def test_bad_subject_id():
    _expect("bad_subject_id", subject_id="")
    _expect("bad_subject_id", subject_id=None)
    _expect("bad_subject_id", subject_id=1)


def test_bad_subject():
    _expect("bad_subject", subject="")
    _expect("bad_subject", subject=None)
    _expect("bad_subject", subject="camera")


def test_bad_frame():
    _expect("bad_frame", frame="")
    _expect("bad_frame", frame=None)
    _expect("bad_frame", frame="global")


def test_bad_unit():
    _expect("bad_unit", unit="")
    _expect("bad_unit", unit=None)
    _expect("bad_unit", unit="foot")


def test_global_for_local():
    _expect("global_for_local", global_for_local=True)


def test_renderer_owned():
    _expect("renderer_owned", renderer_owned=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", global_for_local=1)
    _expect("dishonest_claim", renderer_owned="yes")
    _expect("dishonest_claim", holds_sol=None)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol="false")


def test_positional_args_raise_type_error():
    with pytest.raises(TypeError):
        check_local_frame("subject-1", "avatar")
