"""Observation of name registration and rename checks.

Nothing is registered and nothing is stored. No I/O. No Solana.
Slur filters are not implemented; a claim that they are enforced is deferred.
"""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


_RESERVED_FIRST = frozenset({"kimmy", "chad"})
_RESERVED_LAST = frozenset({"apis", "steward"})


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _two_ascii_letter_parts(display):
    if not isinstance(display, str):
        return None
    parts = display.split(" ")
    if len(parts) != 2:
        return None
    first, last = parts
    if not first or not last:
        return None
    if not first.isascii() or not first.isalpha():
        return None
    if not last.isascii() or not last.isalpha():
        return None
    return first, last


def check_name_registration(
    *,
    display,
    authority=False,
    surname_in_catalog=True,
    already_taken=False,
    is_rename=False,
    filter_enforced=False,
    client_filter_authoritative=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _require_bool(authority)
    _require_bool(surname_in_catalog)
    _require_bool(already_taken)
    _require_bool(is_rename)
    _require_bool(filter_enforced)
    _require_bool(client_filter_authoritative)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)

    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    if filter_enforced:
        raise ObservationError("deferred_filter")
    if client_filter_authoritative:
        raise ObservationError("client_not_authority")

    parts = _two_ascii_letter_parts(display)
    if parts is None:
        raise ObservationError("bad_shape")
    first, last = parts

    if first.lower() in _RESERVED_FIRST or last.lower() in _RESERVED_LAST:
        if authority is not True:
            raise ObservationError("reserved")

    if surname_in_catalog is not True:
        raise ObservationError("surname_missing")
    if already_taken is True:
        raise ObservationError("duplicate")

    return {
        "kind": "name_registration",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
        "is_rename": is_rename,
    }
