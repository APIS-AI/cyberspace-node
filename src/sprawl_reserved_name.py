class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_RESERVED_FIRST = ("kimmy", "chad")
_RESERVED_LAST = ("apis", "steward")
_ASCII_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def _ascii_name(value):
    if not isinstance(value, str) or value == "":
        return False
    for character in value:
        if character not in _ASCII_LETTERS:
            return False
    return True


def check_reserved_name(
    *,
    first,
    last,
    authority=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    flags = (authority, holds_sol, writes_balance, routes_sol)
    if any(not isinstance(flag, bool) for flag in flags):
        raise ObservationError("dishonest_claim")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    if not _ascii_name(first) or not _ascii_name(last):
        raise ObservationError("bad_shape")
    reserved = first.casefold() in _RESERVED_FIRST or last.casefold() in _RESERVED_LAST
    if reserved and authority is not True:
        raise ObservationError("reserved")
    return {
        "kind": "reserved_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "reserved": reserved,
        "authority_assigned": reserved and authority is True,
    }
