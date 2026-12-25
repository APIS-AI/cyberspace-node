"""Observe one skeleton scene.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md sections 10.1, 10.2, and 10.5.
A skeleton scene is the minimum representation of what a space contains.
It is not a render state and not a raw database dump.
This check writes nothing, stores nothing, and calls no Solana.
It keeps no balance and does not read a scene store.
The core scene does not embed plugin-specific meaning.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from check_skeleton_scene. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED_FORMS = frozenset({"counts", "summary", "changed_items", "transition"})
_REFUSED_FORMS = frozenset({"raw_dump", "render_state", "plugin_meaning"})


def check_skeleton_scene(
    *,
    has_room: bool,
    has_participants: bool,
    has_portals: bool,
    has_objects: bool,
    has_occupancy: bool,
    form: str,
) -> dict:
    """Observe a skeleton scene. The call stores nothing."""
    if (
        has_room is not True
        or has_participants is not True
        or has_portals is not True
        or has_objects is not True
        or has_occupancy is not True
    ):
        raise ObservationError("scene_incomplete")
    if form in _ACCEPTED_FORMS:
        return {"accepted": True, "form": form}
    if form in _REFUSED_FORMS:
        raise ObservationError(form)
    raise ObservationError("form_unknown")
