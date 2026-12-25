class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_str(value):
    return isinstance(value, str) and value != ""


def _ascii_letters(value):
    return isinstance(value, str) and value.isascii() and value.isalpha()


def _canonical_display_ok(value):
    if not isinstance(value, str):
        return False
    parts = value.split(" ")
    if len(parts) != 2:
        return False
    return _ascii_letters(parts[0]) and _ascii_letters(parts[1])


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _badge_free(canonical_name_display, canonical_surname_overlay):
    if canonical_surname_overlay is None:
        return canonical_name_display
    return canonical_name_display + " " + canonical_surname_overlay


def check_canonical_identity_record(
    *,
    identity_id,
    identity_kind,
    canonical_name_display,
    canonical_name_key,
    status,
    current_key_id,
    anonymity_mode,
    trust_origin,
    canonical_surname_overlay=None,
    public_display_name=None,
    authoritative_display_name=None,
    display_badge_glyph=None,
    includes_private_key=False,
    name_is_proof=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _require_bool(includes_private_key)
    _require_bool(name_is_proof)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)
    if includes_private_key:
        raise ObservationError("private_key")
    if name_is_proof:
        raise ObservationError("name_as_proof")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    if not _nonempty_str(identity_id):
        raise ObservationError("bad_identity")
    if not _nonempty_str(identity_kind):
        raise ObservationError("bad_kind")
    if not _nonempty_str(current_key_id):
        raise ObservationError("bad_key")
    if not _nonempty_str(trust_origin):
        raise ObservationError("bad_trust")
    if not _canonical_display_ok(canonical_name_display):
        raise ObservationError("bad_name")
    if (
        not isinstance(canonical_name_key, str)
        or canonical_name_key != canonical_name_display.lower()
    ):
        raise ObservationError("bad_key_name")
    if status not in ("active", "suspended", "retired"):
        raise ObservationError("bad_status")
    if anonymity_mode not in ("public", "anonymous"):
        raise ObservationError("bad_anonymity")
    if canonical_surname_overlay is not None and not _ascii_letters(
        canonical_surname_overlay
    ):
        raise ObservationError("bad_overlay")
    if display_badge_glyph is not None and not _nonempty_str(display_badge_glyph):
        raise ObservationError("bad_badge")
    badge_free = _badge_free(canonical_name_display, canonical_surname_overlay)
    if public_display_name is not None and public_display_name != badge_free:
        raise ObservationError("bad_public_display")
    if authoritative_display_name is not None:
        if display_badge_glyph is None:
            expected = (
                public_display_name if public_display_name is not None else badge_free
            )
        else:
            expected = display_badge_glyph + " " + badge_free
        if authoritative_display_name != expected:
            raise ObservationError("bad_authoritative_display")
    return {
        "kind": "canonical_identity_record",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": identity_id,
        "continuity_unchanged": True,
    }
