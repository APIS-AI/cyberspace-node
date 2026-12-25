"""Observe local private-key storage.

A private key stays local. Removing a wallet from an identity does not
delete the local file. The registry cannot restore the private key.
World-readable and group-readable modes are refused. A filename of
key.txt is refused. Encrypted storage is preferred and is not required
yet.

Observation only. Writes nothing, stores nothing, calls no Solana, and
keeps no balance. This module does not import the node runtime.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_local_key_storage(
    *,
    location,
    mode,
    filename,
    encrypted=False,
    unlinked_wallet_deletes_file=False,
    registry_can_restore=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one local key-storage claim. Keyword-only. Nothing is stored."""
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")
    if location != "local":
        raise ObservationError("not_local")
    if type(mode) is not int or not 0 <= mode <= 0o777:
        raise ObservationError("bad_mode")
    if mode & 0o007:
        raise ObservationError("world_readable")
    elif mode & 0o070:
        raise ObservationError("group_readable")
    if type(filename) is not str or filename == "":
        raise ObservationError("bad_filename")
    if filename == "key.txt":
        raise ObservationError("key_txt")
    if unlinked_wallet_deletes_file is True:
        raise ObservationError("deleted_on_unlink")
    if registry_can_restore is True:
        raise ObservationError("registry_restore")
    if type(encrypted) is not bool:
        raise ObservationError("bad_encrypted")
    return {
        "kind": "local_key_storage",
        "readable": True,
        "stored": False,
        "file_written": False,
        "prefers_encrypted": True,
        "encrypted": encrypted,
        "mode": mode,
    }
