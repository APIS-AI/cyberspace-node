from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_skeleton_room_authoring import (
    ObservationError,
    check_skeleton_room_authoring,
)


def _kwargs(**overrides):
    base = {
        'operation': 'create_seed',
        'room_id': 'room-1',
        'node_id': 'node-1',
        'title': 'Seed hall',
        'authority': 'owner-1',
        'geometry': 'box',
        'access_envelope': 'open',
        'created_at': '2026-10-07T00:00:00Z',
        'updated_at': '2026-10-07T00:00:00Z',
        'legal': True,
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize(
    'operation',
    ['create_seed', 'grow', 'edit_metadata', 'inspect_geometry'],
)
def test_each_operation_accepted(operation):
    result = check_skeleton_room_authoring(**_kwargs(operation=operation))
    assert result == {
        'accepted': True,
        'operation': operation,
        'room_id': 'room-1',
    }


def test_seed_rejected():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(**_kwargs(legal=False))
    assert caught.value.code == 'seed_rejected'


def test_growth_rejected():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(**_kwargs(operation='grow', legal=False))
    assert caught.value.code == 'growth_rejected'


@pytest.mark.parametrize('operation', ['edit_metadata', 'inspect_geometry'])
def test_edit_rejected(operation):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(**_kwargs(operation=operation, legal=False))
    assert caught.value.code == 'edit_rejected'


@pytest.mark.parametrize('operation', ['create_seed', 'grow'])
@pytest.mark.parametrize('legal', [True, False])
def test_overlap_rejected(operation, legal):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(
            **_kwargs(operation=operation, legal=legal, overlap=True)
        )
    assert caught.value.code == 'overlap_rejected'


@pytest.mark.parametrize(
    'field',
    [
        'operation',
        'room_id',
        'node_id',
        'title',
        'authority',
        'geometry',
        'access_envelope',
        'created_at',
        'updated_at',
    ],
)
def test_field_missing(field):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(**_kwargs(**{field: ''}))
    assert caught.value.code == 'field_missing'


def test_op_unknown():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_room_authoring(**_kwargs(operation='teleport'))
    assert caught.value.code == 'op_unknown'


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_room_authoring(
            'create_seed',
            'room-1',
            'node-1',
            'Seed hall',
            'owner-1',
            'box',
            'open',
            '2026-10-07T00:00:00Z',
            '2026-10-07T00:00:00Z',
            True,
        )
