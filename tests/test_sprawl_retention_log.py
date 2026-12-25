import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_retention_log import (
    ObservationError,
    check_retention_log,
)


def _ok(**overrides):
    payload = {"purpose": "health"}
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_retention_log(**_ok(**overrides))
    assert caught.value.code == code


def test_health():
    result = check_retention_log(**_ok())
    assert result == {
        "kind": "retention_log",
        "readable": True,
        "stored": False,
        "purpose": "health",
        "minimized": True,
    }


def test_application():
    result = check_retention_log(**_ok(purpose="application"))
    assert result == {
        "kind": "retention_log",
        "readable": True,
        "stored": False,
        "purpose": "application",
        "minimized": True,
    }


def test_bounded_abuse():
    result = check_retention_log(
        **_ok(
            purpose="abuse",
            abuse_narrow=True,
            abuse_time_bounded=True,
        )
    )
    assert result == {
        "kind": "retention_log",
        "readable": True,
        "stored": False,
        "purpose": "abuse",
        "minimized": True,
    }


def test_bounded_debug():
    result = check_retention_log(
        **_ok(debug_explicit=True, debug_time_bounded=True)
    )
    assert result["stored"] is False
    assert result["minimized"] is True
    assert result["purpose"] == "health"


def test_bad_purpose():
    _expect("bad_purpose", purpose="forever")
    _expect("bad_purpose", purpose="")
    _expect("bad_purpose", purpose=None)


def test_plaintext_dm():
    _expect("plaintext_dm", plaintext_dm=True)


def test_blind_identity():
    _expect("blind_identity", blind_identity_correlation=True)


def test_ciphertext_dump():
    _expect("ciphertext_dump", purpose="application", raw_ciphertext_dump=True)


def test_ip_identity_pair():
    _expect("ip_identity_pair", stable_ip_identity_pair=True)


def test_indefinite():
    _expect("indefinite", indefinite=True)
    _expect(
        "indefinite",
        purpose="abuse",
        abuse_narrow=True,
        abuse_time_bounded=True,
        indefinite=True,
    )


def test_unbounded_abuse():
    _expect("unbounded_abuse", purpose="abuse")
    _expect("unbounded_abuse", purpose="abuse", abuse_narrow=True)
    _expect("unbounded_abuse", purpose="abuse", abuse_time_bounded=True)


def test_unbounded_debug():
    _expect("unbounded_debug", debug_explicit=True)
    _expect("unbounded_debug", purpose="application", debug_explicit=True, debug_time_bounded=False)
    _expect(
        "unbounded_debug",
        purpose="abuse",
        abuse_narrow=True,
        abuse_time_bounded=True,
        debug_explicit=True,
    )


def test_dishonest_claim():
    _expect("dishonest_claim", plaintext_dm=1)
    _expect("dishonest_claim", blind_identity_correlation="yes")
    _expect("dishonest_claim", raw_ciphertext_dump=None)
    _expect("dishonest_claim", stable_ip_identity_pair=0)
    _expect("dishonest_claim", debug_explicit="true")
    _expect("dishonest_claim", debug_time_bounded=1)
    _expect("dishonest_claim", purpose="abuse", abuse_narrow="yes", abuse_time_bounded=True)
    _expect("dishonest_claim", abuse_time_bounded=None)
    _expect("dishonest_claim", indefinite="no")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", debug_explicit=False, debug_time_bounded=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", purpose="application", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_retention_log("health")
