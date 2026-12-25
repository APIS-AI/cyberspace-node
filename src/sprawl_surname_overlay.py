class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _ascii_letter_word(value):
    return (
        isinstance(value, str)
        and len(value) > 0
        and value.isascii()
        and value.isalpha()
    )


def _require_bool(value):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")


def check_surname_overlay(
    *,
    first,
    last,
    overlay,
    replaces_canonical=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if (
        not _ascii_letter_word(first)
        or not _ascii_letter_word(last)
        or not _ascii_letter_word(overlay)
    ):
        raise ObservationError("bad_shape")
    _require_bool(replaces_canonical)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)
    if replaces_canonical:
        raise ObservationError("replaces_canonical")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    canonical_name_display = first + " " + last
    return {
        "kind": "surname_overlay",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": canonical_name_display,
        "canonical_name_key": canonical_name_display.lower(),
        "presented": canonical_name_display + " " + overlay,
        "uniqueness_anchor": "canonical",
    }
