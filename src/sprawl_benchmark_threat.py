"""Observe a shard benchmark threat response.

protocol/specs/SPRAWL_SHARD_COST_POLICY_V0.md section 8.
No creator attack forces a client past its local policy. Timeout, crash,
VRAM ceiling, and swarm excess fall back to the ghost scaffold. A crash
also blacklists that hash. A swapped weight changes the hash and is
measured again. A clean measurement is not ghosted by this check.
This module does not run a shard, store a blacklist, call Solana, or
return a balance.
"""

_ATTACKS = ("timeout", "crash", "vram_ceiling", "swap", "swarm", "measured")
_GHOST_REQUIRED = ("timeout", "crash", "vram_ceiling", "swarm")
_BLACKLIST_FORBIDDEN = ("timeout", "vram_ceiling", "swarm", "measured")


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _bool_flag(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    return value


def check_benchmark_threat(
    *,
    shard_hash,
    attack,
    ghost=True,
    blacklist=False,
    remeasure=False,
    within_policy=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one benchmark threat observation. Nothing is stored."""
    if not isinstance(shard_hash, str) or shard_hash == "":
        raise ObservationError("bad_hash")
    if attack not in _ATTACKS:
        raise ObservationError("bad_attack")
    ghost = _bool_flag(ghost)
    blacklist = _bool_flag(blacklist)
    remeasure = _bool_flag(remeasure)
    within_policy = _bool_flag(within_policy)
    holds_sol = _bool_flag(holds_sol)
    writes_balance = _bool_flag(writes_balance)
    routes_sol = _bool_flag(routes_sol)
    if within_policy is not True:
        raise ObservationError("forced_over_policy")
    if attack in _GHOST_REQUIRED and ghost is not True:
        raise ObservationError("no_ghost")
    if attack == "crash" and blacklist is not True:
        raise ObservationError("not_blacklisted")
    if attack in _BLACKLIST_FORBIDDEN and blacklist is not False:
        raise ObservationError("bad_blacklist")
    if attack == "swap" and remeasure is not True:
        raise ObservationError("same_hash")
    if attack == "measured":
        if ghost is not False:
            raise ObservationError("still_ghost")
        if remeasure is not False:
            raise ObservationError("same_hash")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "benchmark_threat",
        "readable": True,
        "stored": False,
        "within_policy": True,
        "attack": attack,
        "shard_hash": shard_hash,
    }
