"""Local key storage observation reads a claim and stores nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_local_key_storage import ObservationError, check_local_key_storage


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "location": "local",
        "mode": 0o600,
        "filename": "identity.key",
        "encrypted": False,
    }
    payload.update(overrides)
    return payload


def _accepted(**overrides: object) -> dict[str, object]:
    encrypted = overrides.get("encrypted", False)
    mode = overrides.get("mode", 0o600)
    return {
        "kind": "local_key_storage",
        "readable": True,
        "stored": False,
        "file_written": False,
        "prefers_encrypted": True,
        "encrypted": encrypted,
        "mode": mode,
    }


def _expect(code: str, **overrides: object) -> None:
    with pytest.raises(ObservationError) as raised:
        check_local_key_storage(**_args(**overrides))
    assert raised.value.code == code


def test_accept_mode_0600_encrypted_false() -> None:
    result = check_local_key_storage(**_args())
    assert result == _accepted()


def test_accept_encrypted_true() -> None:
    result = check_local_key_storage(**_args(encrypted=True))
    assert result == _accepted(encrypted=True)


def test_accept_mode_0400() -> None:
    result = check_local_key_storage(**_args(mode=0o400))
    assert result == _accepted(mode=0o400)


def test_accept_mode_0400_encrypted_true() -> None:
    result = check_local_key_storage(**_args(mode=0o400, encrypted=True))
    assert result == _accepted(mode=0o400, encrypted=True)


def test_world_readable_0644() -> None:
    _expect("world_readable", mode=0o644)


def test_group_readable_0640() -> None:
    _expect("group_readable", mode=0o640)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim() -> None:
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", holds_sol=0)


def test_not_local() -> None:
    _expect("not_local", location="remote")
    _expect("not_local", location="Local")
    _expect("not_local", location="")
    _expect("not_local", location=None)


def test_bad_mode() -> None:
    _expect("bad_mode", mode=True)
    _expect("bad_mode", mode=False)
    _expect("bad_mode", mode=-1)
    _expect("bad_mode", mode=0o1000)
    _expect("bad_mode", mode=1.5)
    _expect("bad_mode", mode="600")
    _expect("bad_mode", mode=None)


def test_bad_filename() -> None:
    _expect("bad_filename", filename="")
    _expect("bad_filename", filename=None)
    _expect("bad_filename", filename=1)


def test_key_txt() -> None:
    _expect("key_txt", filename="key.txt")


def test_deleted_on_unlink() -> None:
    _expect("deleted_on_unlink", unlinked_wallet_deletes_file=True)


def test_registry_restore() -> None:
    _expect("registry_restore", registry_can_restore=True)


def test_bad_encrypted() -> None:
    _expect("bad_encrypted", encrypted=None)
    _expect("bad_encrypted", encrypted=1)
    _expect("bad_encrypted", encrypted="yes")
    _expect("bad_encrypted", encrypted=0)


def test_holds_sol_before_later_checks() -> None:
    _expect("holds_sol", holds_sol=True, location="remote", mode=0o644)


def test_writes_balance_before_filename() -> None:
    _expect("writes_balance", writes_balance=True, filename="key.txt")


def test_routes_sol_before_encrypted() -> None:
    _expect("routes_sol", routes_sol=True, encrypted="no")


def test_dishonest_before_location() -> None:
    _expect("dishonest_claim", holds_sol=1, location="remote")


def test_location_before_mode() -> None:
    _expect("not_local", location="cloud", mode=True)


def test_mode_before_filename() -> None:
    _expect("bad_mode", mode=0o1000, filename="")


def test_world_before_group() -> None:
    _expect("world_readable", mode=0o666)


def test_filename_before_key_txt_rules() -> None:
    _expect("bad_filename", filename="")


def test_key_txt_before_unlink() -> None:
    _expect(
        "key_txt",
        filename="key.txt",
        unlinked_wallet_deletes_file=True,
    )


def test_unlink_before_registry() -> None:
    _expect(
        "deleted_on_unlink",
        unlinked_wallet_deletes_file=True,
        registry_can_restore=True,
    )


def test_registry_before_encrypted() -> None:
    _expect("registry_restore", registry_can_restore=True, encrypted=None)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_local_key_storage("local", 0o600, "identity.key")  # type: ignore[misc]
