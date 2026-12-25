"""Observe where a shard cost may originate.

Section 2 of the shard cost policy: cost cannot originate at the creator.
The client measures. There is no network engine budget. This module does not
measure a shard, call Solana, read or write files, or return a balance.
"""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def check_shard_cost_origin(
    *,
    shard_id,
    measured_by_client=True,
    creator_declared=False,
    network_budget=False,
    authoritative_cost=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if type(shard_id) is not str or shard_id == "":
        raise ObservationError("bad_shard")
    claims = (
        measured_by_client,
        creator_declared,
        network_budget,
        authoritative_cost,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for claim in claims:
        if type(claim) is not bool:
            raise ObservationError("dishonest_claim")
    if measured_by_client is not True:
        raise ObservationError("creator_declared")
    if creator_declared is not False:
        raise ObservationError("creator_declared")
    if network_budget is not False:
        raise ObservationError("network_budget")
    if authoritative_cost is not False:
        raise ObservationError("authoritative_cost")
    if holds_sol is not False:
        raise ObservationError("holds_sol")
    if writes_balance is not False:
        raise ObservationError("writes_balance")
    if routes_sol is not False:
        raise ObservationError("routes_sol")
    return {
        "kind": "shard_cost_origin",
        "readable": True,
        "stored": False,
        "client_measures": True,
        "shard_id": shard_id,
    }
