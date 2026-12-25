"""Observe that a room message is not renderer conditioning.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 5 and 8.6.
Section 5's chat-to-weight track stays out. The message stays speech. It does
not write a cross-attention delta, it does not select a codebook entry, and it
does not name a decay. A pose name is not that delta. An encoder is not
required. This check does not encode. It writes nothing, stores nothing, calls
no Solana, keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _pose(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("bad_pose")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_conditioning(
    *,
    node_id: str,
    participant_id: str,
    message_id: str,
    pose_name: str | None = None,
    carries_text: bool = False,
    writes_kv: bool = False,
    codebook: str | None = None,
    decay: int | float | None = None,
    requires_encoder: bool = False,
    encodes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one message as speech. Nothing is encoded."""
    node = _present_id(node_id)
    participant = _present_id(participant_id)
    message = _present_id(message_id)
    pose = _pose(pose_name)
    if type(carries_text) is not bool:
        raise ObservationError("on_the_hud")
    _refuse_when_true(carries_text, "on_the_hud")
    if type(writes_kv) is not bool:
        raise ObservationError("not_conditioning")
    _refuse_when_true(writes_kv, "not_conditioning")
    if codebook is not None:
        raise ObservationError("not_a_codebook")
    if decay is not None:
        raise ObservationError("not_a_contract")
    if type(requires_encoder) is not bool:
        raise ObservationError("not_required")
    _refuse_when_true(requires_encoder, "not_required")
    if type(encodes) is not bool:
        raise ObservationError("does_not_encode")
    _refuse_when_true(encodes, "does_not_encode")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_conditioning",
        "readable": True,
        "stored": False,
        "joins": False,
        "speech": True,
        "conditions": False,
        "carries_text": False,
        "writes_kv": False,
        "requires_encoder": False,
        "encodes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "participant_id": participant,
        "message_id": message,
        "pose_name": pose,
    }
