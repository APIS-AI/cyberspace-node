"""Observe a portal pair as two inventory parts.

Creating the pair yields two parts. This check does not trade, rent, or place
them. It stores nothing, reads nothing, and does not call Solana.
"""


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


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    return value


def check_portal_asset(
    *,
    portal_id,
    part_count,
    placing=False,
    room_edit=False,
    trade_before_signature=False,
    rent_balance=False,
    possession_places=False,
    attachment_changes_footprint=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(portal_id, "bad_portal")
    if isinstance(part_count, bool):
        raise ObservationError("dishonest_claim")
    if type(part_count) is not int or part_count != 2:
        raise ObservationError("bad_parts")
    placing_now = _require_bool(placing)
    room_edit_now = _require_bool(room_edit)
    if placing_now and not room_edit_now:
        raise ObservationError("no_room_edit")
    _refuse_flag(trade_before_signature, "early_trade")
    _refuse_flag(rent_balance, "rent_balance")
    _refuse_flag(possession_places, "possession_places")
    _refuse_flag(attachment_changes_footprint, "attachment_footprint")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "portal_asset",
        "readable": True,
        "stored": False,
        "parts": 2,
        "balance": False,
        "portal_id": portal_id,
    }
