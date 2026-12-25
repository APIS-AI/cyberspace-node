"""Parcel access lists and audio bleed.

Decisions are computed and returned. Nothing is stored, no balance is kept,
and no URL is fetched.
"""


class ParcelAccessError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_AUDIO_SOURCES = ('voice', 'stream', 'user_sound', 'parcel_local')


def _raise_if_sol(*, holds_sol, writes_balance, routes_sol):
    if holds_sol:
        raise ParcelAccessError('holds_sol')
    if writes_balance:
        raise ParcelAccessError('writes_balance')
    if routes_sol:
        raise ParcelAccessError('routes_sol')


def _plain_result():
    return {
        'stored': False,
        'holds_sol': False,
        'writes_balance': False,
        'routes_sol': False,
    }


def check_parcel_access(
    *,
    user_id,
    whitelist,
    blacklist,
    staff_grant=False,
    group_member=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _raise_if_sol(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if user_id is None or user_id == '':
        raise ParcelAccessError('id_missing')
    # Staff grants and group membership never admit and never change the decision.
    _ = (staff_grant, group_member)
    private = bool(whitelist)
    if private:
        if user_id not in whitelist:
            raise ParcelAccessError('not_whitelisted')
    elif blacklist and user_id in blacklist:
        raise ParcelAccessError('blacklisted')
    result = _plain_result()
    result['private'] = private
    result['admitted'] = True
    result['staff_override'] = False
    result['group_is_topology'] = False
    return result


def check_parcel_audio(
    *,
    soundproofed,
    occupant,
    source,
    sound_stream_url=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _raise_if_sol(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if source not in _AUDIO_SOURCES:
        raise ParcelAccessError('bad_source')
    if isinstance(sound_stream_url, str):
        copied_url = sound_stream_url[:]
    else:
        copied_url = sound_stream_url
    open_to_adjacent = not bool(soundproofed)
    result = _plain_result()
    result['source'] = source
    result['sound_stream_url'] = copied_url
    result['fetched'] = False
    result['emits_to_adjacent'] = open_to_adjacent
    result['inherits_from_adjacent'] = open_to_adjacent
    result['occupant_hears'] = bool(occupant)
    return result
