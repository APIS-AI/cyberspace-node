'''Skeleton room authoring observation.

Observation only. Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 8.2 and 8.3.

This function writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not create a room. Room-building depends on parcel
topology, but this module does not import that code.
'''

from __future__ import annotations


class ObservationError(Exception):
    '''Authoring observation rejected. The code attribute names the reason.'''

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_TEXT_FIELDS = (
    'operation',
    'room_id',
    'node_id',
    'title',
    'authority',
    'geometry',
    'access_envelope',
    'created_at',
    'updated_at',
)

_KNOWN_OPERATIONS = (
    'create_seed',
    'grow',
    'edit_metadata',
    'inspect_geometry',
)

_OVERLAP_OPERATIONS = ('create_seed', 'grow')


def check_skeleton_room_authoring(
    *,
    operation: str,
    room_id: str,
    node_id: str,
    title: str,
    authority: str,
    geometry: str,
    access_envelope: str,
    created_at: str,
    updated_at: str,
    legal: bool,
    overlap: bool = False,
) -> dict:
    '''Check a skeleton room authoring step without performing it.

    Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
    sections 8.2 and 8.3.

    authority is the owner identity or the governing authority. This
    function only checks that it is present. It does not record it.

    Room-building depends on parcel topology, but this module does not
    import that code. Nothing is written, stored, or sent to Solana.
    No balance is kept and no room is created.
    '''
    fields = {
        'operation': operation,
        'room_id': room_id,
        'node_id': node_id,
        'title': title,
        'authority': authority,
        'geometry': geometry,
        'access_envelope': access_envelope,
        'created_at': created_at,
        'updated_at': updated_at,
    }
    for name in _TEXT_FIELDS:
        value = fields[name]
        if not isinstance(value, str) or value == '':
            raise ObservationError('field_missing')
    if not isinstance(legal, bool) or not isinstance(overlap, bool):
        raise ObservationError('field_missing')
    if operation not in _KNOWN_OPERATIONS:
        raise ObservationError('op_unknown')
    if overlap and operation in _OVERLAP_OPERATIONS:
        raise ObservationError('overlap_rejected')
    if legal is False:
        if operation == 'create_seed':
            raise ObservationError('seed_rejected')
        if operation == 'grow':
            raise ObservationError('growth_rejected')
        raise ObservationError('edit_rejected')
    return {
        'accepted': True,
        'operation': operation,
        'room_id': room_id,
    }
