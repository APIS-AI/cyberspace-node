class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_AVAILABILITY_MODES = ("public", "reserved", "premium", "retired")


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _ascii_letter_word(value):
    return isinstance(value, str) and value != "" and value.isascii() and value.isalpha()


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_surname_catalog_entry(
    *,
    surname_id,
    surname_display,
    surname_key,
    availability_mode,
    issued_to_identity_id=None,
    claims_new_registration=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(surname_id, "bad_surname")
    if not _ascii_letter_word(surname_display):
        raise ObservationError("bad_display")
    if surname_key != surname_display.lower():
        raise ObservationError("bad_key")
    if availability_mode not in _AVAILABILITY_MODES:
        raise ObservationError("bad_availability")
    if issued_to_identity_id is not None:
        _nonempty_text(issued_to_identity_id, "bad_issued")
    if not isinstance(claims_new_registration, bool):
        raise ObservationError("dishonest_claim")
    if claims_new_registration and availability_mode != "public":
        raise ObservationError("not_public")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "surname_catalog_entry",
        "readable": True,
        "stored": False,
        "surname_id": surname_id,
        "available_for_new": availability_mode == "public",
        "is_balance": False,
        "existing_claim_stays": issued_to_identity_id is not None,
    }
