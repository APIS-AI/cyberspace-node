"""Fold one pull to the stream's fidelity maximum.

protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md section 3.7.
recover pages retained events in order. latest returns the current card
and a skipped count. start_at_now on recover names the end and returns
no history. start_at_now on latest returns that card once.
The same cursor returns an unchanged stub.
A caller that did not keep the tick count passes count_retained=False
and skipped=None. A changed latest card then returns skipped null.
Nothing is stored. The room-message log is not read. Solana is not called.
"""

from sprawl_stream_fidelity import LATEST, check_stream_fidelity


class PullError(Exception):
    def __init__(self, code, detail=None):
        self.code = code
        self.detail = detail
        super().__init__(code)


_PAGE_DEFAULT = 50
_PAGE_MAX = 200


def _scope(value):
    if not isinstance(value, str) or value.strip() == "":
        raise PullError("bad_scope")
    return value


def _limit(value):
    if value is None:
        return _PAGE_DEFAULT
    if isinstance(value, bool) or not isinstance(value, int):
        raise PullError("bad_limit")
    if value < 1 or value > _PAGE_MAX:
        raise PullError("bad_limit")
    return value


def _count(skipped, count_retained):
    if not isinstance(count_retained, bool):
        raise PullError("dishonest_claim")
    if not count_retained:
        if skipped is not None:
            raise PullError("skipped_not_retained")
        return None
    if isinstance(skipped, bool) or not isinstance(skipped, int) or skipped < 0:
        raise PullError("bad_skipped")
    return skipped


def _events(events, scope):
    if not isinstance(events, list):
        raise PullError("bad_events")
    seen = set()
    cleaned = []
    for event in events:
        if not isinstance(event, dict):
            raise PullError("bad_event")
        event_id = event.get("id")
        if not isinstance(event_id, str) or event_id == "" or event_id in seen:
            raise PullError("bad_event")
        if event.get("scope") != scope:
            raise PullError("bad_event")
        body = event.get("body")
        if "predicted" in event or "ghost" in event:
            raise PullError("prediction_not_delivered")
        if isinstance(body, dict) and ("predicted" in body or "ghost" in body):
            raise PullError("prediction_not_delivered")
        seen.add(event_id)
        cleaned.append({"id": event_id, "body": body})
    return cleaned


def _card(card, scope):
    if not isinstance(card, dict):
        raise PullError("bad_card")
    version = card.get("version")
    if not isinstance(version, str) or version == "" or card.get("scope") != scope:
        raise PullError("bad_card")
    body = card.get("body")
    if not isinstance(body, dict):
        raise PullError("bad_card")
    if "predicted" in card or "ghost" in card or "predicted" in body or "ghost" in body:
        raise PullError("prediction_not_delivered")
    return version, body


def _receipt(*, family, name, fidelity, unchanged, items, skipped, next_cursor, has_more):
    return {
        "kind": "stream_pull",
        "family": family,
        "name": name,
        "fidelity": fidelity,
        "unchanged": unchanged,
        "items": items,
        "skipped": skipped,
        "next_cursor": next_cursor,
        "has_more": has_more,
        "predicted": False,
        "stored": False,
        "holds_sol": False,
    }


def _recover_cursor(cursor, scope):
    if not isinstance(cursor, dict):
        raise PullError("invalid_cursor")
    if "version" in cursor:
        raise PullError("invalid_cursor")
    if cursor.get("scope") != scope:
        if "scope" in cursor and cursor.get("scope") != scope:
            raise PullError("cursor_scope_mismatch")
        raise PullError("invalid_cursor")
    if cursor.get("boundary") == "now":
        if cursor.get("id") not in ("", None):
            raise PullError("invalid_cursor")
        return "boundary", ""
    event_id = cursor.get("id")
    if not isinstance(event_id, str) or event_id == "":
        raise PullError("invalid_cursor")
    return "id", event_id


def _pull_recover(*, family, name, fidelity, scope, cursor, start_at_now, limit, events, skipped):
    if skipped != 0:
        raise PullError("skipped_not_recover")
    retained = _events(events, scope)
    if start_at_now:
        if retained:
            next_cursor = {"id": retained[-1]["id"], "scope": scope}
        else:
            next_cursor = {"boundary": "now", "id": "", "scope": scope}
        return _receipt(
            family=family,
            name=name,
            fidelity=fidelity,
            unchanged=False,
            items=[],
            skipped=0,
            next_cursor=next_cursor,
            has_more=False,
        )
    kind, event_id = _recover_cursor(cursor, scope)
    if kind == "boundary":
        page = retained
    else:
        index = next((i for i, event in enumerate(retained) if event["id"] == event_id), None)
        if index is None:
            earliest = None
            if retained:
                earliest = {"id": retained[0]["id"], "scope": scope}
            raise PullError(
                "cursor_expired",
                detail={
                    "resynchronize": "start_at_now",
                    "retention_boundary": earliest,
                },
            )
        page = retained[index + 1 :]
    if not page:
        return _receipt(
            family=family,
            name=name,
            fidelity=fidelity,
            unchanged=True,
            items=[],
            skipped=0,
            next_cursor=cursor,
            has_more=False,
        )
    chosen = page[:limit]
    return _receipt(
        family=family,
        name=name,
        fidelity=fidelity,
        unchanged=False,
        items=chosen,
        skipped=0,
        next_cursor={"id": chosen[-1]["id"], "scope": scope},
        has_more=len(page) > limit,
    )


def _pull_latest(*, family, name, fidelity, scope, cursor, start_at_now, events, card, skipped):
    if events not in (None, []):
        raise PullError("path_not_kept")
    version, body = _card(card, scope)
    next_cursor = {"version": version, "scope": scope}
    if start_at_now:
        if skipped not in (0, None):
            raise PullError("skipped_mismatch")
        return _receipt(
            family=family,
            name=name,
            fidelity=fidelity,
            unchanged=False,
            items=[body],
            skipped=0,
            next_cursor=next_cursor,
            has_more=False,
        )
    if not isinstance(cursor, dict):
        raise PullError("invalid_cursor")
    if "id" in cursor or "boundary" in cursor or "version" not in cursor:
        raise PullError("invalid_cursor")
    if cursor.get("scope") != scope:
        if "scope" in cursor:
            raise PullError("cursor_scope_mismatch")
        raise PullError("invalid_cursor")
    cursor_version = cursor.get("version")
    if not isinstance(cursor_version, str) or cursor_version == "":
        raise PullError("invalid_cursor")
    if cursor_version == version:
        if skipped not in (0, None):
            raise PullError("skipped_mismatch")
        return _receipt(
            family=family,
            name=name,
            fidelity=fidelity,
            unchanged=True,
            items=[],
            skipped=0,
            next_cursor=next_cursor,
            has_more=False,
        )
    return _receipt(
        family=family,
        name=name,
        fidelity=fidelity,
        unchanged=False,
        items=[body],
        skipped=skipped,
        next_cursor=next_cursor,
        has_more=False,
    )


def check_stream_pull(
    *,
    family,
    name,
    scope,
    cursor=None,
    start_at_now=False,
    limit=None,
    events=None,
    card=None,
    skipped=0,
    count_retained=True,
    requested=None,
    fidelity=None,
    ghost=False,
    predicted=False,
    wake_interval=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Return one page for this cursor. No row is written."""
    declared = check_stream_fidelity(
        family=family,
        name=name,
        fidelity=fidelity,
        requested=requested,
        ghost=ghost,
        predicted=predicted,
        wake_interval=wake_interval,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if not isinstance(start_at_now, bool):
        raise PullError("dishonest_claim")
    if start_at_now and cursor is not None:
        raise PullError("invalid_cursor")
    if not start_at_now and cursor is None:
        raise PullError("cursor_required")
    pull_scope = _scope(scope)
    pull_limit = _limit(limit)
    pull_skipped = _count(skipped, count_retained)
    if declared["fidelity"] == LATEST:
        return _pull_latest(
            family=declared["family"],
            name=declared["name"],
            fidelity=declared["fidelity"],
            scope=pull_scope,
            cursor=cursor,
            start_at_now=start_at_now,
            events=events,
            card=card,
            skipped=pull_skipped,
        )
    if pull_skipped is None:
        raise PullError("count_not_recover")
    return _pull_recover(
        family=declared["family"],
        name=declared["name"],
        fidelity=declared["fidelity"],
        scope=pull_scope,
        cursor=cursor,
        start_at_now=start_at_now,
        limit=pull_limit,
        events=events,
        skipped=pull_skipped,
    )
