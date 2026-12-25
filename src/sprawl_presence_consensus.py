'''Observe whether a node presence set agrees at one nonce.

Observation only. Does not publish presence, store the set, read or write
files, or call Solana. The presence hash has no room placement.
'''


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(flag, code):
    if type(flag) is not bool:
        raise ObservationError('dishonest_claim')
    if flag:
        raise ObservationError(code)


def check_presence_consensus(
    *,
    node_id,
    presence_nonce,
    participant_ids,
    compared_nonce,
    room_ids=None,
    mismatch=False,
    grace=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _refuse_flag(holds_sol, 'holds_sol')
    _refuse_flag(writes_balance, 'writes_balance')
    _refuse_flag(routes_sol, 'routes_sol')
    if type(mismatch) is not bool or type(grace) is not bool:
        raise ObservationError('dishonest_claim')
    if type(node_id) is not str or node_id == '':
        raise ObservationError('bad_node')
    if type(presence_nonce) is not int or presence_nonce < 0:
        raise ObservationError('bad_nonce')
    if type(participant_ids) is not list:
        raise ObservationError('bad_participants')
    seen = set()
    for participant_id in participant_ids:
        if type(participant_id) is not str or participant_id == '':
            raise ObservationError('bad_participants')
        if participant_id in seen:
            raise ObservationError('bad_participants')
        seen.add(participant_id)
    if not (room_ids is None or room_ids == []):
        raise ObservationError('room_in_hash')
    if type(compared_nonce) is not int or compared_nonce != presence_nonce:
        raise ObservationError('mismatched_nonce')
    if mismatch and not grace:
        raise ObservationError('persistent_mismatch')
    return {
        'kind': 'presence_consensus',
        'readable': True,
        'stored': False,
        'room_placement': False,
        'node_id': node_id,
        'presence_nonce': presence_nonce,
        'count': len(participant_ids),
    }
