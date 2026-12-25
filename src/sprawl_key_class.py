"""Observe which class a key claims.

Nothing is stored. No key is read, generated, or written. No signature is
checked. No socket is opened. No Solana call is made. A commerce key is
not a balance.
"""


class ObservationError(Exception):
    """Local refusal of a key-class observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_KEY_CLASSES = ("identity", "authority", "service")
_SERVICE_KINDS = ("relay", "plugin_signing", "commerce", "recovery")


def check_key_class(
    *,
    key_class,
    service_kind=None,
    used_as_identity=False,
    mixed_into_identity=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Return the key-class observation, or refuse with ObservationError.

    Keyword-only. A positional call raises TypeError. A commerce service
    key is not a balance.
    """
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")
    if key_class not in _KEY_CLASSES:
        raise ObservationError("bad_class")
    if mixed_into_identity is True:
        raise ObservationError("mixed_into_identity")
    if key_class == "authority" and used_as_identity is True:
        raise ObservationError("authority_as_identity")
    if key_class == "service":
        if service_kind not in _SERVICE_KINDS:
            raise ObservationError("bad_service")
    elif service_kind is not None:
        raise ObservationError("bad_service")
    return {
        "kind": "key_class",
        "readable": True,
        "stored": False,
        "key_class": key_class,
        "separate": True,
        "commerce_is_balance": False,
    }
