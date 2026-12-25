"""Storage split observation tests."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_storage_split import ObservationError, check_storage_split


_BASE = {
    "canonical_backend": "sqlite",
    "runtime_backend": "sqlite",
    "filesystem_kind": "logs",
}


def _accept(filesystem_kind):
    return {
        "kind": "storage_split",
        "readable": True,
        "stored": False,
        "separate": True,
        "sol_writes_commerce": False,
        "filesystem_kind": filesystem_kind,
    }


def _code(**kwargs):
    payload = dict(_BASE)
    payload.update(kwargs)
    with pytest.raises(ObservationError) as caught:
        check_storage_split(**payload)
    return caught.value.code


@pytest.mark.parametrize(
    "filesystem_kind",
    ["logs", "archived_transcript", "artifact_file", "payload_dir"],
)
def test_accept_filesystem_kind(filesystem_kind):
    result = check_storage_split(
        canonical_backend="sqlite",
        runtime_backend="sqlite",
        filesystem_kind=filesystem_kind,
    )
    assert result == _accept(filesystem_kind)
    assert result["kind"] == "storage_split"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["separate"] is True
    assert result["sol_writes_commerce"] is False
    assert result["filesystem_kind"] == filesystem_kind


def test_bad_backend_canonical():
    assert _code(canonical_backend="postgres") == "bad_backend"


def test_bad_backend_runtime():
    assert _code(runtime_backend="postgres") == "bad_backend"


def test_shared_database():
    assert _code(same_database=True) == "shared_database"


def test_bad_filesystem():
    assert _code(filesystem_kind="registry_db") == "bad_filesystem"


def test_retired_ledger():
    assert _code(writes_commerce_for_sol=True) == "retired_ledger"


def test_dm_body():
    assert _code(stores_dm_body=True) == "dm_body"


def test_private_key():
    assert _code(stores_private_key=True) == "private_key"


def test_holds_sol():
    assert _code(holds_sol=True) == "holds_sol"


def test_writes_balance():
    assert _code(writes_balance=True) == "writes_balance"


def test_routes_sol():
    assert _code(routes_sol=True) == "routes_sol"


def test_non_bool_flag():
    assert _code(holds_sol=None) == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_storage_split("sqlite", "sqlite", "logs")
