"""Observe shard-cost open questions.

protocol/specs/SPRAWL_SHARD_COST_POLICY_V0.md sections 11 and 12.

This is V0. Cross-client benchmark sharing stays off. Benchmark signing
stays off. A GPU class is not a budget. Partial render is out of scope.
There is no locked schema.

Observation only. This module stores no schema, calls no Solana, and
returns no balance. It has no imports.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def check_shard_open(
    *,
    question,
    enabled=False,
    used_for_budget=False,
    in_scope=False,
    schema_locked=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if question not in ("sharing", "signing", "gpu_class", "partial_render"):
        raise ObservationError("bad_question")
    for flag in (
        enabled,
        used_for_budget,
        in_scope,
        schema_locked,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        _require_bool(flag)
    if schema_locked is not False:
        raise ObservationError("schema_locked")
    if used_for_budget is not False:
        raise ObservationError("class_budget")
    if in_scope is not False:
        raise ObservationError("in_scope")
    if enabled is True:
        if question == "sharing":
            raise ObservationError("sharing_on")
        if question == "signing":
            raise ObservationError("signing_on")
        raise ObservationError("closed_question")
    if holds_sol is not False:
        raise ObservationError("holds_sol")
    if writes_balance is not False:
        raise ObservationError("writes_balance")
    if routes_sol is not False:
        raise ObservationError("routes_sol")
    return {
        "kind": "shard_open",
        "readable": True,
        "stored": False,
        "open": True,
        "question": question,
    }
