"""Build one compact scene card from values the runtime already holds.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md sections 10.2
through 10.5. A card is a count, a short summary, and lightweight
placements. It is not a raw room row and it carries no plugin state.
This module writes nothing, stores nothing, and calls no Solana.
"""

from __future__ import annotations

_CARDS = frozenset(
    {
        "world",
        "current_room",
        "participants",
        "portals",
        "scene_objects",
        "movement_state",
    }
)
_MODES = frozenset({"walk", "run"})
_FLAGS = frozenset({"blocks_movement", "blocks_authoring", "movable"})


class SceneInspectError(Exception):
    """Refusal from a scene-card build. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _text(value: object, code: str) -> str:
    if type(value) is not str or value.strip() == "":
        raise SceneInspectError(code)
    return value


def _num(value: object, code: str = "bad_position") -> float:
    if isinstance(value, bool) or type(value) not in (int, float):
        raise SceneInspectError(code)
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise SceneInspectError(code)
    return number


def _bounds(value: object) -> dict[str, float]:
    if type(value) is not dict:
        raise SceneInspectError("bad_bounds")
    return {key: _num(value.get(key), "bad_bounds") for key in ("min_x", "min_y", "min_z", "max_x", "max_y", "max_z")}


def _position(value: object) -> dict[str, float]:
    if type(value) is not dict:
        raise SceneInspectError("bad_position")
    return {key: _num(value.get(key)) for key in ("x", "y", "z")}


def _summary(text: str) -> str:
    if len(text) > 240:
        raise SceneInspectError("bad_summary")
    word: list[str] = []
    for char in text.lower():
        if char.isalpha():
            word.append(char)
            continue
        if word and "".join(word) == "balance":
            raise SceneInspectError("unrelated")
        word = []
    if word and "".join(word) == "balance":
        raise SceneInspectError("unrelated")
    return text


def _status_broken(text: str) -> bool:
    for char in text:
        code = ord(char)
        if char in "\u2028\u2029" or code < 32 or code == 127 or 128 <= code <= 159:
            return True
    return False


def _changed(updated_at: object, since: str | None, identity: str) -> list[str]:
    if since is None:
        return []
    if type(updated_at) is str and updated_at > since:
        return [identity]
    return []


def transition_summary(value: object) -> dict[str, object] | None:
    """The four-field room-change record, or None when this is not that record.

    Extra keys stay off the card. A stay keeps ``prior_room_id`` empty.
    A room change keeps the prior room and cannot use ``none``.
    """
    if type(value) is not dict:
        return None
    changed = value.get("changed")
    kind = value.get("kind")
    current = value.get("current_room_id")
    prior = value.get("prior_room_id")
    if type(changed) is not bool or type(kind) is not str or kind == "":
        return None
    if type(current) is not str or current == "":
        return None
    if changed:
        if type(prior) is not str or prior == "" or prior == current or kind == "none":
            return None
    elif prior is not None:
        return None
    return {
        "changed": changed,
        "kind": kind,
        "prior_room_id": prior if changed else None,
        "current_room_id": current,
    }


def object_envelope(item: dict) -> dict[str, object]:
    """One object placement. Plugin state and metadata stay out."""
    if type(item) is not dict:
        raise SceneInspectError("bad_object")
    flags = item.get("interaction_flags") or {}
    if type(flags) is not dict:
        raise SceneInspectError("bad_flags")
    clean: dict[str, bool] = {}
    for key, value in flags.items():
        if key not in _FLAGS or type(value) is not bool:
            raise SceneInspectError("plugin_meaning")
        clean[key] = value
    envelope: dict[str, object] = {
        "object_id": _text(item.get("object_id"), "id_missing"),
        "kind": _text(item.get("object_kind") or item.get("kind"), "id_missing"),
        "owner_ref": _text(item.get("owner_identity_id") or item.get("owner_ref"), "id_missing"),
        "position": _position(item.get("position")),
        "interaction_flags": clean,
    }
    pointer = item.get("artifact_pointer")
    if pointer is not None:
        envelope["artifact_pointer"] = _text(pointer, "id_missing")
    return envelope


def build_scene_card(
    *,
    card: str,
    world: dict | None = None,
    room: dict | None = None,
    participants: list | None = None,
    portals: list | None = None,
    objects: list | None = None,
    movement: list | None = None,
    since: str | None = None,
) -> dict[str, object]:
    """Return one compact card. The call stores nothing."""
    if type(card) is not str or card not in _CARDS:
        raise SceneInspectError("bad_card")
    if since is not None and (type(since) is not str or since.strip() == ""):
        raise SceneInspectError("bad_since")

    if card == "world":
        if type(world) is not dict:
            raise SceneInspectError("world_missing")
        count = world.get("room_count")
        if type(count) is not int or isinstance(count, bool) or count < 0:
            raise SceneInspectError("bad_count")
        node_id = _text(world.get("node_id"), "id_missing")
        bounds = _bounds(world.get("bounds"))
        return {
            "kind": "scene_card",
            "card": "world",
            "count": count,
            "summary": _summary(f"node {node_id} holds {count} rooms"),
            "changed": [],
            "compact": True,
            "node_id": node_id,
            "bounds": bounds,
        }

    if card == "current_room":
        if type(room) is not dict:
            raise SceneInspectError("room_missing")
        room_id = _text(room.get("room_id"), "id_missing")
        title = _text(room.get("title"), "id_missing")
        count = room.get("occupant_count")
        if type(count) is not int or isinstance(count, bool) or count < 0:
            raise SceneInspectError("bad_count")
        return {
            "kind": "scene_card",
            "card": "current_room",
            "count": count,
            "summary": _summary(f"{title} holds {count} occupants"),
            "changed": [],
            "compact": True,
            "room_id": room_id,
            "title": title,
            "bounds": _bounds(room.get("bounds")),
        }

    if card == "participants":
        rows = participants or []
        if type(rows) is not list:
            raise SceneInspectError("bad_participants")
        items = []
        changed: list[str] = []
        for row in rows:
            if type(row) is not dict:
                raise SceneInspectError("bad_participants")
            identity = _text(row.get("participant_id"), "id_missing")
            item = {"participant_id": identity, "position": _position(row.get("position"))}
            status = row.get("status")
            if status not in (None, ""):
                if type(status) is not str or len(status) > 32 or _status_broken(status):
                    raise SceneInspectError("bad_status")
                item["status"] = status
            items.append(item)
            changed.extend(_changed(row.get("updated_at"), since, identity))
        return _list_card("participants", items, changed, f"{len(items)} participants")

    if card == "portals":
        rows = portals or []
        if type(rows) is not list:
            raise SceneInspectError("bad_portals")
        items = []
        changed = []
        for row in rows:
            if type(row) is not dict:
                raise SceneInspectError("bad_portals")
            identity = _text(row.get("portal_pair_id"), "id_missing")
            ends = row.get("ends") or []
            if type(ends) is not list:
                raise SceneInspectError("bad_portals")
            clean_ends = []
            for end in ends:
                if type(end) is not dict:
                    raise SceneInspectError("bad_portals")
                clean_ends.append(
                    {
                        "portal_id": _text(end.get("portal_id"), "bad_portals"),
                        "room_id": end.get("room_id") or "",
                        "placed": end.get("placed") is True,
                    }
                )
            items.append(
                {
                    "portal_pair_id": identity,
                    "open": row.get("open") is True,
                    "active": row.get("active") is True,
                    "ends": clean_ends,
                }
            )
            changed.extend(_changed(row.get("updated_at"), since, identity))
        return _list_card("portals", items, changed, f"{len(items)} portals")

    if card == "scene_objects":
        rows = objects or []
        if type(rows) is not list:
            raise SceneInspectError("bad_object")
        items = []
        changed = []
        for row in rows:
            envelope = object_envelope(row)
            items.append(envelope)
            changed.extend(_changed(row.get("updated_at"), since, str(envelope["object_id"])))
        return _list_card("scene_objects", items, changed, f"{len(items)} objects")

    rows = movement or []
    if type(rows) is not list:
        raise SceneInspectError("bad_movement")
    items = []
    changed = []
    for row in rows:
        if type(row) is not dict:
            raise SceneInspectError("bad_movement")
        identity = _text(row.get("participant_id"), "id_missing")
        item: dict[str, object] = {"participant_id": identity, "position": _position(row.get("position"))}
        mode = row.get("movement_mode")
        if mode is not None:
            if type(mode) is not str or mode not in _MODES:
                raise SceneInspectError("bad_movement")
            item["movement_mode"] = mode
        if "transition" in row:
            summary = transition_summary(row.get("transition"))
            if summary is None:
                raise SceneInspectError("bad_movement")
            item["transition"] = summary
        items.append(item)
        changed.extend(_changed(row.get("updated_at"), since, identity))
    return _list_card("movement_state", items, changed, f"{len(items)} placements")


def _list_card(card: str, items: list, changed: list[str], summary: str) -> dict[str, object]:
    return {
        "kind": "scene_card",
        "card": card,
        "count": len(items),
        "summary": _summary(summary),
        "changed": changed,
        "compact": True,
        "items": items,
    }
