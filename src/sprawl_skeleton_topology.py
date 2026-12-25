'''Observe skeleton topology without changing the world.

Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 8.4 and 8.5.

This observation writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not edit geometry. Room contact does not create a
traversable edge. A click-to-place, drag-to-grow, or dimension-entry
tool is client ergonomics. The core owns acceptance and rejection. A
client_only record is not that decision.
'''

from __future__ import annotations


class ObservationError(Exception):
    '''Refusal raised by a skeleton topology observation.

    code is the first matching refusal from sections 8.4 and 8.5 of
    protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md.
    '''

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_skeleton_topology(
    *,
    permitted: bool,
    overlap: bool,
    blocking_boundary: bool,
    on_grid: bool,
    adjacency_claimed_traversable: bool,
    resolution_determinate: bool,
    client_only: bool,
) -> dict:
    '''Accept a skeleton topology claim or refuse it.

    Keyword-only. Writes nothing, stores nothing, calls no Solana,
    keeps no balance, and does not edit geometry. Room contact does
    not create a traversable edge. Click-to-place, drag-to-grow, and
    dimension-entry tools are client ergonomics. The core owns
    acceptance and rejection. A client_only record is not that decision.

    Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
    sections 8.4 and 8.5.
    '''
    if not permitted:
        raise ObservationError('permission_denied')
    if overlap:
        raise ObservationError('overlap_rejected')
    if blocking_boundary:
        raise ObservationError('boundary_blocked')
    if not on_grid:
        raise ObservationError('grid_rejected')
    if adjacency_claimed_traversable:
        raise ObservationError('adjacency_not_traversal')
    if not resolution_determinate:
        raise ObservationError('resolution_ambiguous')
    if client_only:
        raise ObservationError('client_not_authority')
    return {'accepted': True}
