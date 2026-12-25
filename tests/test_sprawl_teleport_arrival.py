from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_teleport_arrival as arrival  # noqa: E402


GRAPHIC = b"GIF89a-card"
MEDIA = "image/gif"
TEXT = "Welcome in"


def _card(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "scope": "parcel",
        "scope_id": "parcel-gate",
        "arrival_text": TEXT,
        "graphic": GRAPHIC,
        "media_type": MEDIA,
    }
    body.update(overrides)
    return arrival.check_teleport_card(**body)  # type: ignore[arg-type]


def _edit(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "scope": "parcel",
        "scope_id": "parcel-gate",
        "role_keys": ["parcel.manage_teleport"],
    }
    body.update(overrides)
    return arrival.check_teleport_card_edit(**body)  # type: ignore[arg-type]


def _fetch(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "scope": "parcel",
        "scope_id": "parcel-gate",
        "kind": "portal",
        "phase": "teleporting",
        "audience": "core",
        "arrival_text": TEXT,
        "graphic": GRAPHIC,
        "media_type": MEDIA,
    }
    body.update(overrides)
    return arrival.check_teleport_fetch(**body)  # type: ignore[arg-type]


def _raises(code: str, call) -> None:
    try:
        call()
    except arrival.ArrivalError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_card_keeps_text_for_core_and_names_the_plugin_graphic() -> None:
    card = _card()
    assert card["arrival_text"] == TEXT
    assert card["graphic"] == GRAPHIC
    assert card["media_type"] == MEDIA
    assert card["graphic_size"] == len(GRAPHIC)
    assert card["text_in_core"] is True
    assert card["graphic_audience"] == "plugin"
    assert card["core_renders_graphic"] is False
    assert card["moves_landing"] is False
    assert card["stored"] is False
    assert card["holds_sol"] is False
    empty = _card(arrival_text="", graphic=b"", media_type=None)
    assert empty["arrival_text"] is None
    assert empty["graphic"] is None
    assert empty["graphic_size"] == 0
    room = _card(scope="room", scope_id="room-hall", arrival_text=None, graphic=None, media_type=None)
    assert room["scope"] == "room"
    assert room["arrival_text"] is None


def test_text_and_graphic_limits() -> None:
    _raises("text_too_long", lambda: _card(arrival_text="x" * (arrival.TEXT_LIMIT + 1)))
    _raises("bad_text", lambda: _card(arrival_text=12))
    _raises("graphic_too_large", lambda: _card(graphic=b"g" * (arrival.GRAPHIC_LIMIT + 1)))
    _raises("bad_graphic", lambda: _card(graphic="GIF89a-card"))
    _raises("bad_media", lambda: _card(media_type="video/mp4"))
    _raises("bad_media", lambda: _card(media_type="image/jpeg"))
    _raises("media_without_graphic", lambda: _card(graphic=None, media_type=MEDIA))
    _raises("bad_scope", lambda: _card(scope="node"))
    _raises("id_missing", lambda: _card(scope_id=""))
    for media in ("image/gif", "image/webp", "image/apng", "image/png"):
        card = _card(media_type=media)
        assert card["media_type"] == media
    exact = _card(arrival_text="y" * arrival.TEXT_LIMIT, graphic=b"g" * arrival.GRAPHIC_LIMIT)
    assert exact["graphic_size"] == arrival.GRAPHIC_LIMIT


def test_a_parcel_edit_requires_manage_teleport() -> None:
    edited = _edit()
    assert edited["scope"] == "parcel"
    assert edited["edited"] is False
    assert edited["core_renders_graphic"] is False
    _raises("missing_key", lambda: _edit(role_keys=[]))
    _raises(
        "missing_key",
        lambda: _edit(role_keys=[], actor_is_owner=True, actor_is_node_owner=True, has_room_edit=True),
    )
    _raises("missing_key", lambda: _edit(role_keys=["room.edit"]))
    _raises("direct_grant", lambda: _edit(direct_user_grant=True))
    _raises("holds_sol", lambda: _edit(holds_sol=True))
    _raises("moves_landing", lambda: _edit(moves_landing=True))


def test_a_room_edit_requires_room_edit() -> None:
    edited = _edit(scope="room", scope_id="room-hall", permissions=["room.edit"], role_keys=None)
    assert edited["scope"] == "room"
    _raises(
        "missing_permission",
        lambda: _edit(scope="room", scope_id="room-hall", permissions=["parcel.manage_teleport"]),
    )
    _raises(
        "missing_permission",
        lambda: _edit(scope="room", scope_id="room-hall", role_keys=["parcel.manage_teleport"]),
    )
    _raises("bad_scope", lambda: _edit(scope="zone"))


def test_a_simple_teleport_fetches_nothing() -> None:
    fetched = _fetch()
    assert fetched["fetch_text"] is False
    assert fetched["fetch_graphic"] is False
    assert fetched["fetched"] is False
    assert fetched["arrival_text"] is None
    assert fetched["graphic_available"] is False
    assert fetched["graphic_withheld"] is False
    assert fetched["displayed"] is False
    assert fetched["cached"] is False
    assert fetched["cache_key"] is None
    assert fetched["text_in_core"] is False
    assert "graphic" not in fetched
    assert "media_type" not in fetched
    assert fetched["image_url"] is None
    assert fetched["core_displays_image"] is False
    assert fetched["client_may_cache"] is False
    assert fetched["plugin_may_display"] is False
    assert GRAPHIC not in repr(fetched).encode()
    assert arrival.core_teleport_text(fetched) is None


def test_the_toggles_fetch_separately() -> None:
    text_only = _fetch(fetch_text=True)
    assert text_only["arrival_text"] == TEXT
    assert text_only["fetched"] is True
    assert text_only["displayed"] is True
    assert text_only["text_in_core"] is True
    assert text_only["graphic_available"] is False
    assert "graphic" not in text_only
    assert arrival.core_teleport_text(text_only) == TEXT
    graphic_only = _fetch(fetch_graphic=True)
    assert graphic_only["arrival_text"] is None
    assert graphic_only["graphic_withheld"] is True
    assert graphic_only["graphic_available"] is True
    assert graphic_only["displayed"] is False
    assert graphic_only["image_url"] == "/teleport-notice/parcel/parcel-gate"
    assert graphic_only["core_displays_image"] is False
    assert graphic_only["client_may_cache"] is True
    assert graphic_only["plugin_may_display"] is True
    assert "graphic" not in graphic_only
    assert GRAPHIC not in repr(graphic_only).encode()
    assert arrival.core_teleport_text(graphic_only) is None
    _raises("bad_toggle", lambda: _fetch(fetch_text="yes"))
    _raises("not_teleport", lambda: _fetch(kind="walk", fetch_text=True))
    _raises("bad_phase", lambda: _fetch(phase="landed", fetch_text=True))
    _raises("bad_audience", lambda: _fetch(audience="browser", fetch_text=True))


def test_core_shows_text_during_any_teleport_and_withholds_the_graphic() -> None:
    for kind in ("portal", "directory", "parcel", "room", "cross_node", "home"):
        fetched = _fetch(kind=kind, fetch_text=True, fetch_graphic=True)
        assert fetched["teleport_kind"] == kind
        assert arrival.core_teleport_text(fetched) == TEXT
        assert fetched["graphic_withheld"] is True
        assert fetched["image_url"] == "/teleport-notice/parcel/parcel-gate"
        assert fetched["core_displays_image"] is False
        assert "graphic" not in fetched
        assert GRAPHIC not in repr(fetched).encode()
    _raises("graphic_not_core", lambda: arrival.core_teleport_text({"audience": "core", "graphic": GRAPHIC}))
    _raises("not_core", lambda: arrival.core_teleport_text({"audience": "plugin", "phase": "teleporting"}))


def test_a_plugin_can_read_the_graphic() -> None:
    url = "/teleport-notice/parcel/parcel-gate"
    fetched = _fetch(audience="plugin", fetch_text=True, fetch_graphic=True)
    assert fetched["image_url"] == url
    assert fetched["displayed"] is True
    assert fetched["core_displays_image"] is False
    assert fetched["plugin_may_display"] is True
    assert "graphic" not in fetched
    assert "media_type" not in fetched
    assert GRAPHIC not in repr(fetched).encode()
    payload = arrival.plugin_teleport_payload(fetched)
    assert payload["arrival_text"] == TEXT
    assert payload["image_url"] == url
    assert payload["displayed"] is True
    assert payload["core_renders_graphic"] is False
    assert payload["plugin_may_display"] is True
    text_only = _fetch(audience="plugin", fetch_text=True)
    assert "graphic" not in text_only
    assert text_only["image_url"] is None
    assert arrival.plugin_teleport_payload(text_only)["image_url"] is None
    for audience in ("text_client", "agent"):
        seen = _fetch(audience=audience, fetch_graphic=True)
        assert seen["image_url"] == url
        assert seen["core_displays_image"] is False
        assert "graphic" not in seen
        assert GRAPHIC not in repr(seen).encode()
    _raises("not_plugin", lambda: arrival.plugin_teleport_payload(_fetch(fetch_text=True)))


def test_approaching_a_portal_caches_and_does_not_display() -> None:
    cached = _fetch(
        phase="approach",
        approaching=True,
        portal_id="portal-west",
        audience="plugin",
        fetch_text=True,
        fetch_graphic=True,
    )
    assert cached["cached"] is True
    assert cached["displayed"] is False
    assert cached["cache_key"] == "parcel:parcel-gate"
    assert cached["image_url"] == "/teleport-notice/parcel/parcel-gate"
    assert cached["client_may_cache"] is True
    assert cached["plugin_may_display"] is False
    assert cached["core_displays_image"] is False
    assert "graphic" not in cached
    assert GRAPHIC not in repr(cached).encode()
    remembered: dict[str, object] = {}
    assert arrival.cache_arrival_image(remembered, cached) == cached["image_url"]
    assert remembered[cached["image_url"]] is None
    assert arrival.cache_arrival_image(remembered, cached, body=GRAPHIC) == cached["image_url"]
    assert remembered[cached["image_url"]] == GRAPHIC
    assert arrival.plugin_teleport_payload(cached)["cached"] is True
    assert arrival.plugin_teleport_payload(cached)["displayed"] is False
    core_cached = _fetch(
        phase="approach",
        approaching=True,
        portal_id="portal-west",
        fetch_text=True,
    )
    assert core_cached["cached"] is True
    assert core_cached["displayed"] is False
    assert "graphic" not in core_cached
    assert arrival.core_teleport_text(core_cached) is None
    quiet = _fetch(phase="approach", approaching=True, portal_id="portal-west")
    assert quiet["fetched"] is False
    assert quiet["cached"] is False
    assert "graphic" not in quiet
    _raises("preload_not_portal", lambda: _fetch(phase="approach", kind="directory", approaching=True, portal_id="portal-west"))
    _raises("preload_not_portal", lambda: _fetch(phase="approach", approaching=False, portal_id="portal-west"))
    _raises("id_missing", lambda: _fetch(phase="approach", approaching=True))
    _raises("holds_sol", lambda: _fetch(holds_sol=True, fetch_text=True))
    _raises("moves_landing", lambda: _fetch(moves_landing=True, fetch_text=True))
