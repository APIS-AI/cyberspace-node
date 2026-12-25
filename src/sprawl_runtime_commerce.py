"""Observe whether a runtime method is current commerce.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Commerce
Primitives and section 4. ensure_commerce_account, credit_account,
transfer_between_accounts, create_escrow, release_escrow, list_accounts,
list_transfers, and list_escrows are the retired server ledger. They are
not current. A listed SOL price does not wait in create_escrow. The runtime
does not record a balance that stands in for SOL. There is no internal
economy. This function does not delete code, does not store
anything, opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations

_RETIRED_SERVER_LEDGER = frozenset(
    {
        "ensure_commerce_account",
        "credit_account",
        "transfer_between_accounts",
        "create_escrow",
        "release_escrow",
        "list_accounts",
        "list_transfers",
        "list_escrows",
    }
)


class ObservationError(Exception):
    """Commerce observation refused the method name.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Commerce
    Primitives and section 4. ``code`` is method_missing, retired_ledger,
    or method_unknown. This type stores nothing and opens nothing.
    """

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_commerce(*, method: str) -> dict:
    """Classify one runtime method name. Observation only.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Commerce
    Primitives and section 4. ensure_commerce_account, credit_account,
    transfer_between_accounts, create_escrow, release_escrow, list_accounts,
    list_transfers, and list_escrows are the retired server ledger. They are
    not current. A listed SOL price does not wait in create_escrow. The
    runtime does not record a balance that stands in for SOL. There is no
    internal economy. This function does not delete
    code, does not store anything, opens no file, socket, database, or clock,
    calls no Solana, and returns no balance.

    ``method`` is keyword-only. A missing or empty name is method_missing.
    ``none`` is accepted and not current. A retired ledger name is
    retired_ledger. Any other name, including create_room, is method_unknown.
    """
    if not isinstance(method, str) or method == "":
        raise ObservationError("method_missing")
    if method == "none":
        return {"accepted": True, "current": False}
    if method in _RETIRED_SERVER_LEDGER:
        raise ObservationError("retired_ledger")
    raise ObservationError("method_unknown")
