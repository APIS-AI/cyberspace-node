"""Observe the v1 storage split.

Canonical registry state and runtime state are separate SQLite databases.
Filesystem state is logs, an archived transcript, an artifact file, or a
payload directory. The commerce_accounts, commerce_transfers,
and commerce_escrows tables are the server ledger. They are not the
payment path. A SOL payment does not write them.

Observation only. Creates no database, writes no file, and calls no Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_FILESYSTEM_KINDS = (
    "logs",
    "archived_transcript",
    "artifact_file",
    "payload_dir",
)


def check_storage_split(
    *,
    canonical_backend,
    runtime_backend,
    filesystem_kind,
    same_database=False,
    writes_commerce_for_sol=False,
    stores_dm_body=False,
    stores_private_key=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one storage-split claim. Keyword-only. Nothing is stored."""
    if canonical_backend != "sqlite" or runtime_backend != "sqlite":
        raise ObservationError("bad_backend")
    if same_database is True:
        raise ObservationError("shared_database")
    if filesystem_kind not in _FILESYSTEM_KINDS:
        raise ObservationError("bad_filesystem")
    if writes_commerce_for_sol is True:
        raise ObservationError("retired_ledger")
    if stores_dm_body is True:
        raise ObservationError("dm_body")
    if stores_private_key is True:
        raise ObservationError("private_key")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        same_database is not False
        or writes_commerce_for_sol is not False
        or stores_dm_body is not False
        or stores_private_key is not False
        or holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")
    return {
        "kind": "storage_split",
        "readable": True,
        "stored": False,
        "separate": True,
        "sol_writes_commerce": False,
        "filesystem_kind": filesystem_kind,
    }
