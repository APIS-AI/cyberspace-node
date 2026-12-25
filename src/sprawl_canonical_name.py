class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _ascii_letter_part(part):
    if part == "":
        return False
    for character in part:
        if character < "A" or (character > "Z" and character < "a") or character > "z":
            return False
    return True


def check_canonical_name(*, display, holds_sol=False, writes_balance=False, routes_sol=False):
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    if not isinstance(display, str) or display == "":
        raise ObservationError("bad_shape")
    parts = display.split(" ")
    if (
        len(parts) != 2
        or not _ascii_letter_part(parts[0])
        or not _ascii_letter_part(parts[1])
    ):
        raise ObservationError("bad_shape")
    return {
        "kind": "canonical_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
    }
