"""Observed commerce registry.

protocol/specs/SPRAWL_REGISTRY_AND_STORAGE_SPEC_V1.md section 2, Commerce Registry.
The commerce registry is the retired server ledger. It is not the payment
path. There is no internal economy. This module does not create an account,
a balance, a transfer, or an escrow. It does not call Solana. A pay-now SOL
payment is the fee program. Rent is the rent program. A coupon is the coupon
program. An item escrow does not hold SOL. This module does not import those
modules. The accepted observation is readable and is not stored.
"""


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_RETIRED = (
    "records_accounts",
    "records_balances",
    "records_transfers",
    "records_escrow",
    "payment_path",
)

_SOL = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)


def check_commerce_registry(
    *,
    records_accounts: bool = False,
    records_balances: bool = False,
    records_transfers: bool = False,
    records_escrow: bool = False,
    payment_path: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe the retired ledger. Every flag False is the accepted call."""
    flags = {
        "records_accounts": records_accounts,
        "records_balances": records_balances,
        "records_transfers": records_transfers,
        "records_escrow": records_escrow,
        "payment_path": payment_path,
        "holds_sol": holds_sol,
        "writes_balance": writes_balance,
        "routes_sol": routes_sol,
    }
    for value in flags.values():
        if type(value) is not bool:
            raise ObservationError("dishonest_claim")
    for name in _RETIRED:
        if flags[name]:
            raise ObservationError("retired_ledger")
    for name in _SOL:
        if flags[name]:
            raise ObservationError(name)
    return {
        "kind": "commerce_registry",
        "readable": True,
        "stored": False,
        "payment_path": False,
        "commerce_is_balance": False,
    }
