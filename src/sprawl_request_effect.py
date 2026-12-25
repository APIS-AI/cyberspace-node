# Observe how a group.membership consent decision would take effect.
# Pure check: it does not write, keep a balance, store a signature, or assign a role.

from __future__ import annotations

REQUEST_KIND = 'group.membership'

REQUEST_STATES = frozenset(
    {'pending', 'accepted', 'declined', 'expired', 'revoked'}
)
MEMBERSHIP_STATES = frozenset({'invited', 'active', 'suspended', 'removed'})
EFFECTS = frozenset(
    {'membership', 'stream', 'one_shot', 'social_link', 'timed_access'}
)
ONGOING_EFFECTS = frozenset({'stream', 'social_link', 'timed_access'})
CLOSED_STATES = frozenset({'declined', 'expired', 'revoked'})


class RequestEffectError(ValueError):
    """Refusal from check_request_effect. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_request_effect(
    *,
    request_kind: str,
    request_state: str,
    membership_state: str,
    effect: str,
    leave_invited: bool = False,
    pending_whitelist: bool = False,
    durable_from_pending: bool = False,
    assign_role: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict:
    if request_kind != REQUEST_KIND:
        raise RequestEffectError('kind_unsupported')
    if request_state not in REQUEST_STATES:
        raise RequestEffectError('bad_state')
    if membership_state not in MEMBERSHIP_STATES:
        raise RequestEffectError('bad_membership')
    if effect not in EFFECTS:
        raise RequestEffectError('bad_effect')
    if holds_sol:
        raise RequestEffectError('holds_sol')
    if writes_balance:
        raise RequestEffectError('writes_balance')
    if routes_sol:
        raise RequestEffectError('routes_sol')
    if leave_invited:
        raise RequestEffectError('still_invited')
    if durable_from_pending and request_state != 'accepted':
        raise RequestEffectError('pending_not_durable')

    accepted = request_state == 'accepted'
    if assign_role and not accepted:
        raise RequestEffectError('needs_active_member')

    if accepted:
        pending_grant = False
        active = True
        durable = True
        membership_state_after = 'active'
        whitelist_removed = False
    elif request_state in CLOSED_STATES:
        pending_grant = False
        active = False
        durable = False
        membership_state_after = 'removed'
        whitelist_removed = True
    elif membership_state == 'invited':
        pending_grant = True
        active = False
        durable = False
        membership_state_after = 'invited'
        whitelist_removed = False
    else:
        pending_grant = False
        active = False
        durable = False
        membership_state_after = membership_state
        whitelist_removed = False

    if pending_whitelist and not accepted:
        pending_whitelist_after = True
        durable = False
    else:
        pending_whitelist_after = False

    ongoing = bool(accepted and effect in ONGOING_EFFECTS)

    return {
        'kind': 'request_effect',
        'stored': False,
        'holds_sol': False,
        'writes_balance': False,
        'routes_sol': False,
        'role_assigned': False,
        'pending_grant': pending_grant,
        'active': active,
        'durable': durable,
        'membership_state_after': membership_state_after,
        'whitelist_removed': whitelist_removed,
        'pending_whitelist_after': pending_whitelist_after,
        'ongoing': ongoing,
    }
