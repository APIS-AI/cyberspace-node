"""Access lists and parcel audio policy."""

import sys
from pathlib import Path

import pytest

_NODE = Path(__file__).resolve().parent.parent
_ROOT = _NODE.parent
for _entry in (str(_ROOT), str(_NODE)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

try:
    from node.sprawl_parcel_access import (
        ParcelAccessError,
        check_parcel_access,
        check_parcel_audio,
    )
except ImportError:
    from sprawl_parcel_access import (
        ParcelAccessError,
        check_parcel_access,
        check_parcel_audio,
    )


def _flags(result):
    assert result['stored'] is False
    assert result['holds_sol'] is False
    assert result['writes_balance'] is False
    assert result['routes_sol'] is False
    assert 'balance' not in result


def test_private_whitelist_admits_listed_user():
    result = check_parcel_access(
        user_id='ada',
        whitelist=['ada', 'bea'],
        blacklist=[],
    )
    assert result['private'] is True
    assert result['admitted'] is True
    assert result['staff_override'] is False
    assert result['group_is_topology'] is False
    _flags(result)


def test_whitelist_wins_over_blacklist():
    result = check_parcel_access(
        user_id='ada',
        whitelist=['ada'],
        blacklist=['ada'],
    )
    assert result['private'] is True
    assert result['admitted'] is True
    assert result['staff_override'] is False
    assert result['group_is_topology'] is False
    _flags(result)


def test_public_user_not_blacklisted():
    result = check_parcel_access(
        user_id='ada',
        whitelist=[],
        blacklist=['bea'],
    )
    assert result['private'] is False
    assert result['admitted'] is True
    assert result['staff_override'] is False
    assert result['group_is_topology'] is False
    _flags(result)


def test_public_blacklist():
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_access(
            user_id='bea',
            whitelist=[],
            blacklist=['bea'],
            staff_grant=True,
            group_member=True,
        )
    assert caught.value.code == 'blacklisted'


def test_staff_grant_does_not_admit():
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_access(
            user_id='cy',
            whitelist=['ada'],
            blacklist=[],
            staff_grant=True,
        )
    assert caught.value.code == 'not_whitelisted'


def test_group_member_does_not_admit():
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_access(
            user_id='cy',
            whitelist=['ada'],
            blacklist=[],
            group_member=True,
        )
    assert caught.value.code == 'not_whitelisted'


def test_staff_and_group_do_not_change_admission():
    result = check_parcel_access(
        user_id='ada',
        whitelist=[],
        blacklist=[],
        staff_grant=True,
        group_member=True,
    )
    assert result['private'] is False
    assert result['admitted'] is True
    assert result['staff_override'] is False
    assert result['group_is_topology'] is False
    _flags(result)


def test_blacklist_ignored_on_private_parcel():
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_access(
            user_id='bea',
            whitelist=['ada'],
            blacklist=['bea'],
        )
    assert caught.value.code == 'not_whitelisted'


def test_soundproofed_blocks_both_directions():
    result = check_parcel_audio(
        soundproofed=True,
        occupant=True,
        source='voice',
    )
    assert result['emits_to_adjacent'] is False
    assert result['inherits_from_adjacent'] is False
    assert result['occupant_hears'] is True
    assert result['fetched'] is False
    _flags(result)


def test_open_audio_both_directions():
    result = check_parcel_audio(
        soundproofed=False,
        occupant=False,
        source='stream',
    )
    assert result['emits_to_adjacent'] is True
    assert result['inherits_from_adjacent'] is True
    assert result['occupant_hears'] is False
    assert result['fetched'] is False
    _flags(result)


def test_local_hearing_follows_occupant():
    inside = check_parcel_audio(
        soundproofed=True,
        occupant=True,
        source='parcel_local',
        sound_stream_url='https://example.invalid/local',
    )
    outside = check_parcel_audio(
        soundproofed=False,
        occupant=False,
        source='user_sound',
        sound_stream_url=None,
    )
    assert inside['occupant_hears'] is True
    assert outside['occupant_hears'] is False
    assert inside['sound_stream_url'] == 'https://example.invalid/local'
    assert inside['fetched'] is False
    assert outside['sound_stream_url'] is None
    assert outside['fetched'] is False
    _flags(inside)
    _flags(outside)


@pytest.mark.parametrize(
    ('kwargs', 'code'),
    [
        ({'user_id': None, 'whitelist': [], 'blacklist': []}, 'id_missing'),
        ({'user_id': '', 'whitelist': ['ada'], 'blacklist': []}, 'id_missing'),
        (
            {'user_id': 'bea', 'whitelist': [], 'blacklist': ['bea']},
            'blacklisted',
        ),
        (
            {'user_id': 'cy', 'whitelist': ['ada'], 'blacklist': []},
            'not_whitelisted',
        ),
        (
            {
                'user_id': 'ada',
                'whitelist': [],
                'blacklist': [],
                'holds_sol': True,
            },
            'holds_sol',
        ),
        (
            {
                'user_id': 'ada',
                'whitelist': [],
                'blacklist': [],
                'writes_balance': True,
            },
            'writes_balance',
        ),
        (
            {
                'user_id': 'ada',
                'whitelist': [],
                'blacklist': [],
                'routes_sol': True,
            },
            'routes_sol',
        ),
    ],
)
def test_access_refusal_codes(kwargs, code):
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_access(**kwargs)
    assert caught.value.code == code


@pytest.mark.parametrize('source', ['voice', 'stream', 'user_sound', 'parcel_local'])
def test_audio_sources_accepted(source):
    result = check_parcel_audio(
        soundproofed=False,
        occupant=True,
        source=source,
    )
    assert result['source'] == source
    assert result['fetched'] is False
    _flags(result)


@pytest.mark.parametrize('source', ['', None, 'music', 'VOICE'])
def test_bad_source(source):
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_audio(
            soundproofed=False,
            occupant=True,
            source=source,
        )
    assert caught.value.code == 'bad_source'


@pytest.mark.parametrize('flag', ['holds_sol', 'writes_balance', 'routes_sol'])
def test_audio_sol_refusals(flag):
    kwargs = {
        'soundproofed': False,
        'occupant': True,
        'source': 'voice',
        flag: True,
    }
    with pytest.raises(ParcelAccessError) as caught:
        check_parcel_audio(**kwargs)
    assert caught.value.code == flag


def test_functions_are_keyword_only():
    with pytest.raises(TypeError):
        check_parcel_access('ada', [], [])
    with pytest.raises(TypeError):
        check_parcel_audio(True, True, 'voice')
