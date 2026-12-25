"""Observation-only retention log check. Nothing is stored."""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


_PURPOSES = ("health", "abuse", "application")


def check_retention_log(
    *,
    purpose,
    plaintext_dm=False,
    blind_identity_correlation=False,
    raw_ciphertext_dump=False,
    stable_ip_identity_pair=False,
    debug_explicit=False,
    debug_time_bounded=False,
    abuse_narrow=False,
    abuse_time_bounded=False,
    indefinite=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if purpose not in _PURPOSES:
        raise ObservationError("bad_purpose")

    flags = (
        plaintext_dm,
        blind_identity_correlation,
        raw_ciphertext_dump,
        stable_ip_identity_pair,
        debug_explicit,
        debug_time_bounded,
        abuse_narrow,
        abuse_time_bounded,
        indefinite,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if type(flag) is not bool:
            raise ObservationError("dishonest_claim")

    if plaintext_dm:
        raise ObservationError("plaintext_dm")
    if blind_identity_correlation:
        raise ObservationError("blind_identity")
    if raw_ciphertext_dump:
        raise ObservationError("ciphertext_dump")
    if stable_ip_identity_pair:
        raise ObservationError("ip_identity_pair")
    if indefinite:
        raise ObservationError("indefinite")

    if purpose == "abuse" and not (abuse_narrow and abuse_time_bounded):
        raise ObservationError("unbounded_abuse")

    if debug_explicit:
        if not debug_time_bounded:
            raise ObservationError("unbounded_debug")
    elif debug_time_bounded:
        raise ObservationError("dishonest_claim")

    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")

    return {
        "kind": "retention_log",
        "readable": True,
        "stored": False,
        "purpose": purpose,
        "minimized": True,
    }
