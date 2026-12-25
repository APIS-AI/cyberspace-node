class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _limit(value):
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ObservationError("bad_limit")


def _pending(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ObservationError("bad_pending")


def _filter_value(value):
    if value is None:
        return
    if isinstance(value, str):
        if value == "":
            raise ObservationError("bad_filter")
        return
    if isinstance(value, tuple) and len(value) > 0:
        for item in value:
            if isinstance(item, bool) or not isinstance(item, str) or item == "":
                raise ObservationError("bad_filter")
        return
    raise ObservationError("bad_filter")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_inbox_collect(
    *,
    limit,
    pending,
    room_id=None,
    event_kinds=None,
    node_owns_backlog=False,
    force_full_read=False,
    high_volume_invalid=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
    includes_private_key=False,
):
    _limit(limit)
    _pending(pending)
    _filter_value(room_id)
    _filter_value(event_kinds)
    _refuse_flag(node_owns_backlog, "node_backlog")
    _refuse_flag(force_full_read, "force_full_read")
    _refuse_flag(high_volume_invalid, "high_volume_invalid")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    _refuse_flag(includes_private_key, "private_key")
    if limit is None:
        taken = pending
        pending_remaining = 0
    else:
        taken = min(limit, pending)
        pending_remaining = pending - taken
    return {
        "kind": "inbox_collect",
        "readable": True,
        "stored": False,
        "taken": taken,
        "pending_remaining": pending_remaining,
        "pending_matching_remaining": pending_remaining,
    }
