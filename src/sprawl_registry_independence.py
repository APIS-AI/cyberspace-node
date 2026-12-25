"""Observe node and registry independence.

protocol/specs/SPRAWL_REGISTRY_AND_STORAGE_SPEC_V1.md sections 8 and 9.
Nodes are standalone. Registries are standalone. KLAW is not a required
dependency. Key recovery, wallet verification, federated registry, object
blob policy, and banlist storage are deferred. A richer commerce ledger is
not built. There is no internal economy. This module does not start a
service and does not call Solana. The accepted observation is readable and
is not stored.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_DEFERRED = (
    "key_recovery",
    "wallet_verification",
    "federated_registry",
    "object_blob_policy",
    "banlist_storage",
)

_FLAGS = (
    "node_standalone",
    "registry_standalone",
    "klaw_required",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)


def check_registry_independence(
    *,
    node_standalone,
    registry_standalone,
    klaw_required,
    deferred=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    flags = {
        "node_standalone": node_standalone,
        "registry_standalone": registry_standalone,
        "klaw_required": klaw_required,
        "holds_sol": holds_sol,
        "writes_balance": writes_balance,
        "routes_sol": routes_sol,
    }
    for name in _FLAGS:
        if type(flags[name]) is not bool:
            raise ObservationError("dishonest_claim")
    if node_standalone is not True or registry_standalone is not True:
        raise ObservationError("not_standalone")
    if klaw_required is not False:
        raise ObservationError("klaw_required")
    if deferred is None:
        pass
    elif deferred in _DEFERRED:
        raise ObservationError("deferred")
    elif deferred == "commerce_ledger":
        raise ObservationError("retired_ledger")
    else:
        raise ObservationError("bad_deferred")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "registry_independence",
        "readable": True,
        "stored": False,
        "node_standalone": True,
        "registry_standalone": True,
        "klaw_required": False,
    }
