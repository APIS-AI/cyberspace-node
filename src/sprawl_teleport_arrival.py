"""Observe one teleport arrival card.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md section 9.

A parcel and a room may each carry text and a small graphic for someone
who is teleporting in. Core shows the text while the teleport is in
progress and does not draw the graphic. A plugin draws the image.
The teleport result gives the text and an image URL, not the image bytes.
A plugin, a text client, or an agent may fetch that URL. The client may
cache it.

fetch_text and fetch_graphic are separate. A simple teleport leaves both
false and fetches nothing. An approach to a portal may cache the URL.
The cache does not display it. The notice is shown during any teleport.
A walk is not a teleport.

Editing a parcel card requires parcel.manage_teleport. Editing a room
card requires room.edit. This module calls those checks and does not copy
them. Owner, node owner, and room.edit do not edit a parcel card.

The text limit is 240 characters. The graphic limit is 32768 bytes.
The accepted types are image/gif, image/webp, image/apng, and image/png.
This module does not decode the image.

Nothing here is stored. The card does not move a landing point, hold SOL,
write a balance, or route SOL.
"""

from __future__ import annotations

from sprawl_authoring_grant import AuthoringError, check_authoring_grant
from sprawl_parcel_permission import ParcelPermissionError, check_parcel_permission

TEXT_LIMIT = 240
GRAPHIC_LIMIT = 32768

_MEDIA = frozenset({"image/gif", "image/webp", "image/apng", "image/png"})
_SCOPES = frozenset({"parcel", "room"})
_KINDS = frozenset({"portal", "directory", "parcel", "room", "cross_node", "home"})
_PHASES = frozenset({"approach", "teleporting"})
_AUDIENCES = frozenset({"core", "plugin", "text_client", "agent"})
_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


class ArrivalError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ArrivalError(code)


def _text(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str:
        raise ArrivalError("bad_text")
    if value == "":
        return None
    if len(value) > TEXT_LIMIT:
        raise ArrivalError("text_too_long")
    return value


def _graphic(graphic: object, media_type: object) -> tuple[bytes | None, str | None]:
    if graphic is None or graphic == b"":
        if media_type is not None:
            raise ArrivalError("media_without_graphic")
        return None, None
    if type(graphic) is not bytes:
        raise ArrivalError("bad_graphic")
    if len(graphic) > GRAPHIC_LIMIT:
        raise ArrivalError("graphic_too_large")
    if type(media_type) is not str or media_type not in _MEDIA:
        raise ArrivalError("bad_media")
    return graphic, media_type


def _scope(scope: object, scope_id: object) -> tuple[str, str]:
    if type(scope) is not str or scope not in _SCOPES:
        raise ArrivalError("bad_scope")
    if type(scope_id) is not str or scope_id == "":
        raise ArrivalError("id_missing")
    return scope, scope_id


def _quiet(extra: dict[str, object]) -> dict[str, object]:
    result: dict[str, object] = {
        "stored": False,
        "moves_landing": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "core_renders_graphic": False,
    }
    result.update(extra)
    return result


def _money(
    *,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
    moves_landing: object,
) -> None:
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    _refuse(moves_landing, "moves_landing")


def check_teleport_card(
    *,
    scope: object,
    scope_id: object,
    arrival_text: object = None,
    graphic: object = None,
    media_type: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_landing: object = False,
) -> dict[str, object]:
    """Accept one card. The graphic stays on the card record for the editor."""
    _money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
    found_scope, found_id = _scope(scope, scope_id)
    text = _text(arrival_text)
    blob, media = _graphic(graphic, media_type)
    return _quiet(
        {
            "kind": "teleport_card",
            "scope": found_scope,
            "scope_id": found_id,
            "arrival_text": text,
            "graphic": blob,
            "media_type": media,
            "graphic_size": 0 if blob is None else len(blob),
            "text_in_core": True,
            "graphic_audience": "plugin",
        }
    )


def check_teleport_card_edit(
    *,
    scope: object,
    scope_id: object,
    role_keys: object = None,
    permissions: object = None,
    direct_user_grant: object = False,
    actor_is_owner: object = False,
    actor_is_group_owner: object = False,
    actor_is_node_owner: object = False,
    has_room_edit: object = False,
    has_group_admin: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_landing: object = False,
) -> dict[str, object]:
    """Require the edit key. A direct user grant is not that key."""
    _money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
    _refuse(direct_user_grant, "direct_grant")
    found_scope, found_id = _scope(scope, scope_id)
    if found_scope == "parcel":
        keys = role_keys if role_keys is not None else []
        try:
            check_parcel_permission(
                action="manage_teleport",
                role_keys=keys,
                direct_user_grant=False,
                actor_is_owner=actor_is_owner is True,
                actor_is_group_owner=actor_is_group_owner is True,
                actor_is_node_owner=actor_is_node_owner is True,
                has_room_edit=has_room_edit is True,
                has_group_admin=has_group_admin is True,
            )
        except ParcelPermissionError as exc:
            raise ArrivalError(exc.code) from exc
    else:
        granted = permissions if type(permissions) is list else []
        try:
            check_authoring_grant(
                action="room.edit",
                permissions=granted,  # type: ignore[arg-type]
            )
        except AuthoringError as exc:
            raise ArrivalError(exc.code) from exc
    return _quiet(
        {
            "kind": "teleport_card_edit",
            "scope": found_scope,
            "scope_id": found_id,
            "edited": False,
        }
    )


def _toggle(value: object) -> bool:
    if type(value) is not bool:
        raise ArrivalError("bad_toggle")
    return value


def _portal(portal_id: object, required: bool) -> str | None:
    if portal_id is None:
        if required:
            raise ArrivalError("id_missing")
        return None
    if type(portal_id) is not str or portal_id == "":
        raise ArrivalError("id_missing")
    return portal_id


def _notice_url(scope: object, scope_id: object) -> str:
    if type(scope) is not str or scope not in _SCOPES:
        raise ArrivalError("bad_scope")
    if (
        type(scope_id) is not str
        or scope_id == ""
        or any(char not in _ID_CHARS for char in scope_id)
    ):
        raise ArrivalError("id_missing")
    return f"/teleport-notice/{scope}/{scope_id}"


def check_teleport_fetch(
    *,
    scope: object,
    scope_id: object,
    kind: object,
    phase: object,
    audience: object,
    arrival_text: object = None,
    graphic: object = None,
    media_type: object = None,
    fetch_text: object = False,
    fetch_graphic: object = False,
    approaching: object = False,
    portal_id: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_landing: object = False,
) -> dict[str, object]:
    """Fetch the card for one teleport. Both toggles default off."""
    _money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
    card = check_teleport_card(
        scope=scope,
        scope_id=scope_id,
        arrival_text=arrival_text,
        graphic=graphic,
        media_type=media_type,
    )
    if type(kind) is not str or kind not in _KINDS:
        raise ArrivalError("not_teleport")
    if type(phase) is not str or phase not in _PHASES:
        raise ArrivalError("bad_phase")
    if type(audience) is not str or audience not in _AUDIENCES:
        raise ArrivalError("bad_audience")
    want_text = _toggle(fetch_text)
    want_graphic = _toggle(fetch_graphic)
    if type(approaching) is not bool:
        raise ArrivalError("bad_toggle")
    if phase == "approach":
        if kind != "portal" or approaching is not True:
            raise ArrivalError("preload_not_portal")
        named_portal = _portal(portal_id, True)
    else:
        named_portal = _portal(portal_id, approaching is True)
    text_out = card["arrival_text"] if want_text else None
    blob = card["graphic"]
    image_url = (
        _notice_url(card["scope"], card["scope_id"])
        if want_graphic and blob is not None
        else None
    )
    has_text = bool(want_text and text_out is not None)
    displayed = phase == "teleporting" and (
        has_text or (audience == "plugin" and image_url is not None)
    )
    cached = phase == "approach" and (want_text or want_graphic)
    result = _quiet(
        {
            "kind": "teleport_fetch",
            "scope": card["scope"],
            "scope_id": card["scope_id"],
            "teleport_kind": kind,
            "phase": phase,
            "audience": audience,
            "portal_id": named_portal,
            "fetch_text": want_text,
            "fetch_graphic": want_graphic,
            "fetched": want_text or want_graphic,
            "arrival_text": text_out,
            "image_url": image_url,
            "graphic_available": image_url is not None,
            "graphic_withheld": bool(want_graphic and blob is not None),
            "displayed": displayed,
            "cached": cached,
            "cache_key": f"{card['scope']}:{card['scope_id']}" if cached else None,
            "text_in_core": audience == "core" and phase == "teleporting" and has_text,
            "graphic_audience": "plugin",
            "core_displays_image": False,
            "client_may_cache": image_url is not None,
            "plugin_may_display": phase == "teleporting" and image_url is not None,
        }
    )
    return result


def core_teleport_text(fetch: object) -> str | None:
    """Return the line core shows. A graphic is not a core display."""
    if type(fetch) is not dict:
        raise ArrivalError("bad_fetch")
    if "graphic" in fetch or fetch.get("core_renders_graphic") is True:
        raise ArrivalError("graphic_not_core")
    if fetch.get("audience") != "core":
        raise ArrivalError("not_core")
    if fetch.get("phase") != "teleporting" or fetch.get("fetch_text") is not True:
        return None
    text = fetch.get("arrival_text")
    if text is None:
        return None
    if type(text) is not str:
        raise ArrivalError("bad_text")
    return text


def plugin_teleport_payload(fetch: object) -> dict[str, object]:
    """Return the text and the image URL a plugin may render."""
    if type(fetch) is not dict or fetch.get("audience") != "plugin":
        raise ArrivalError("not_plugin")
    if "graphic" in fetch:
        raise ArrivalError("graphic_bytes")
    want_text = fetch.get("fetch_text") is True
    want_graphic = fetch.get("fetch_graphic") is True
    return {
        "arrival_text": fetch.get("arrival_text") if want_text else None,
        "image_url": fetch.get("image_url") if want_graphic else None,
        "displayed": fetch.get("phase") == "teleporting" and fetch.get("displayed") is True,
        "cached": fetch.get("cached") is True,
        "core_renders_graphic": False,
        "plugin_may_display": fetch.get("plugin_may_display") is True,
    }


def cache_arrival_image(
    cache: dict[str, object],
    fetch: dict[str, object],
    body: bytes | None = None,
) -> str | None:
    """Remember an image URL from a teleport result. This does not draw it."""
    if type(cache) is not dict or type(fetch) is not dict:
        raise ArrivalError("bad_cache")
    if fetch.get("core_renders_graphic") is not False or fetch.get("core_displays_image") is True:
        raise ArrivalError("core_displays_image")
    if "graphic" in fetch:
        raise ArrivalError("graphic_bytes")
    if fetch.get("client_may_cache") is not True:
        return None
    url = fetch.get("image_url")
    if type(url) is not str or not url.startswith("/teleport-notice/"):
        return None
    if body is not None:
        if type(body) is not bytes or len(body) < 1:
            raise ArrivalError("bad_graphic")
        if len(body) > GRAPHIC_LIMIT:
            raise ArrivalError("graphic_too_large")
        cache[url] = body
    else:
        cache[url] = None
    return url
