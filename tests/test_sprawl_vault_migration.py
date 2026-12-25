import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_migration import (
    ObservationError,
    check_vault_migration,
)


def _valid(**overrides):
    payload = {
        "subject_id": "subject-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_migration(**_valid(**overrides))
    assert caught.value.code == code


def test_open_export():
    result = check_vault_migration(**_valid())
    assert result == {
        "kind": "vault_migration",
        "readable": True,
        "stored": False,
        "legible": True,
        "hostage": False,
        "subject_id": "subject-1",
        "blocked": False,
    }


def test_blocked_active_custody():
    result = check_vault_migration(
        **_valid(blocked=True, reason="active_custody")
    )
    assert result == {
        "kind": "vault_migration",
        "readable": True,
        "stored": False,
        "legible": True,
        "hostage": False,
        "subject_id": "subject-1",
        "blocked": True,
    }


def test_bad_subject():
    _expect("bad_subject", subject_id="")


def test_not_exportable():
    _expect("not_exportable", records_exportable=False)


def test_refs_not_exportable():
    _expect("refs_not_exportable", payload_refs_exportable=False)


def test_rewrite_history():
    _expect("rewrite_history", rewrites_history=True)


def test_hostage():
    _expect("hostage", hostage=True)


def test_seamless_required():
    _expect("seamless_required", seamless_required=True)


def test_silent_block():
    _expect("silent_block", blocked=True, reason="")


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", records_exportable=1)


def test_dishonest_reason():
    _expect("dishonest_claim", reason=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_migration("subject-1")
