'''Tests for skeleton topology observation, sections 8.4 and 8.5.'''

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_NODE_DIR = Path(__file__).resolve().parent.parent
if str(_NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(_NODE_DIR / "src"))

from sprawl_skeleton_topology import ObservationError, check_skeleton_topology

_ACCEPT = {
    'permitted': True,
    'overlap': False,
    'blocking_boundary': False,
    'on_grid': True,
    'adjacency_claimed_traversable': False,
    'resolution_determinate': True,
    'client_only': False,
}


def _call(**overrides: bool) -> dict:
    kwargs = dict(_ACCEPT)
    kwargs.update(overrides)
    return check_skeleton_topology(**kwargs)


def test_accept() -> None:
    assert _call() == {'accepted': True}


def test_permission_denied() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(permitted=False)
    assert caught.value.code == 'permission_denied'


def test_overlap_rejected() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(overlap=True)
    assert caught.value.code == 'overlap_rejected'


def test_boundary_blocked() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(blocking_boundary=True)
    assert caught.value.code == 'boundary_blocked'


def test_grid_rejected() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(on_grid=False)
    assert caught.value.code == 'grid_rejected'


def test_adjacency_not_traversal() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(adjacency_claimed_traversable=True)
    assert caught.value.code == 'adjacency_not_traversal'


def test_resolution_ambiguous() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(resolution_determinate=False)
    assert caught.value.code == 'resolution_ambiguous'


def test_client_not_authority() -> None:
    with pytest.raises(ObservationError) as caught:
        _call(client_only=True)
    assert caught.value.code == 'client_not_authority'


def test_positional_arguments_rejected() -> None:
    with pytest.raises(TypeError):
        check_skeleton_topology(True, False, False, True, False, True, False)
