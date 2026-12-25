class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _canonical_display(value):
    if not isinstance(value, str):
        raise ObservationError("bad_canonical")
    parts = value.split(" ")
    if len(parts) != 2:
        raise ObservationError("bad_canonical")
    for part in parts:
        if part == "" or not part.isascii() or not part.isalpha():
            raise ObservationError("bad_canonical")


def check_display_label(
    *,
    canonical_display,
    display_label,
    presentation_name,
    avatar_name=None,
    replaces_canonical=False,
    avatar_hides_identity=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _canonical_display(canonical_display)
    _nonempty_text(display_label, "bad_label")
    _nonempty_text(presentation_name, "bad_label")
    if avatar_name is not None:
        _nonempty_text(avatar_name, "bad_label")
    _refuse_flag(replaces_canonical, "replaces_canonical")
    _refuse_flag(avatar_hides_identity, "identity_hidden")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "display_label",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": canonical_display,
        "local_only": True,
    }
