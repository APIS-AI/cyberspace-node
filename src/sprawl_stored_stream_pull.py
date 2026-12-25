"""Read one stored stream and fold it through the pull.

protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md section 3.7.
room_messages and room.on_message read the room-message log.
positions and object.on_position_change read spatial_positions.
The room-message page is not replaced. The position row is not rewritten.
auth_proof is not a stream field. Position metadata stays off the card.
The version of a position is the card. updated_at is not the version.
A stored position does not keep a tick count, so a changed card
returns skipped null. Solana is not called.
"""

import hashlib
import json
import sqlite3

from sprawl_stream_pull import PullError, check_stream_pull


_MESSAGE_STREAMS = frozenset((
    ("feature_channel", "room_messages"),
    ("plugin_signal", "room.on_message"),
))
_ROOM_POSITIONS = ("feature_channel", "positions")
_OBJECT_POSITION = ("plugin_signal", "object.on_position_change")


def _version(body):
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _number(value):
    if value is None:
        return None
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise PullError("bad_card")
    return number


def _position_body(row):
    room_id = row["room_id"]
    return {
        "entity_kind": str(row["entity_kind"]),
        "entity_id": str(row["entity_id"]),
        "room_id": None if room_id is None else str(room_id),
        "x": _number(row["x"]),
        "y": _number(row["y"]),
        "z": _number(row["z"]),
        "vx": _number(row["vx"]),
        "vy": _number(row["vy"]),
        "vz": _number(row["vz"]),
    }


def _message_events(conn, room_id):
    rows = conn.execute(
        """
        SELECT message_id, room_id, sender_participant_id, sender_identity_id,
               sender_display_name, target, message_kind, body,
               artifact_links_json, timestamp, is_system_authored
        FROM room_messages
        WHERE room_id = ?
        ORDER BY timestamp ASC, message_id ASC
        """,
        (room_id,),
    ).fetchall()
    events = []
    for row in rows:
        try:
            links = json.loads(row["artifact_links_json"] or "[]")
        except json.JSONDecodeError as exc:
            raise PullError("bad_event") from exc
        if not isinstance(links, list):
            raise PullError("bad_event")
        events.append({
            "id": str(row["message_id"]),
            "scope": room_id,
            "body": {
                "message_id": str(row["message_id"]),
                "room_id": str(row["room_id"]),
                "sender_participant_id": str(row["sender_participant_id"]),
                "sender_identity_id": str(row["sender_identity_id"]),
                "sender_display_name": str(row["sender_display_name"]),
                "target": str(row["target"]),
                "message_kind": str(row["message_kind"]),
                "body": row["body"],
                "artifact_links": links,
                "timestamp": str(row["timestamp"]),
                "is_system_authored": bool(row["is_system_authored"]),
            },
        })
    return events


def _room_card(conn, room_id):
    rows = conn.execute(
        """
        SELECT entity_kind, entity_id, room_id, x, y, z, vx, vy, vz
        FROM spatial_positions
        WHERE room_id = ?
        ORDER BY entity_kind ASC, entity_id ASC
        """,
        (room_id,),
    ).fetchall()
    body = {"positions": [_position_body(row) for row in rows]}
    return {"version": _version(body), "scope": room_id, "body": body}


def _object_card(conn, object_id):
    row = conn.execute(
        """
        SELECT entity_kind, entity_id, room_id, x, y, z, vx, vy, vz
        FROM spatial_positions
        WHERE entity_kind = 'object' AND entity_id = ?
        """,
        (object_id,),
    ).fetchone()
    if row is None:
        raise PullError("position_missing")
    body = _position_body(row)
    return {"version": _version(body), "scope": object_id, "body": body}


def pull_stored_stream(
    conn,
    *,
    family,
    name,
    scope,
    cursor=None,
    start_at_now=False,
    limit=None,
    requested=None,
):
    """Return one page from the stored rows. No row is written."""
    if not isinstance(conn, sqlite3.Connection):
        raise PullError("bad_store")
    key = (family, name)
    if key in _MESSAGE_STREAMS:
        return check_stream_pull(
            family=family,
            name=name,
            scope=scope,
            cursor=cursor,
            start_at_now=start_at_now,
            limit=limit,
            requested=requested,
            events=_message_events(conn, scope),
        )
    if key == _ROOM_POSITIONS:
        return check_stream_pull(
            family=family,
            name=name,
            scope=scope,
            cursor=cursor,
            start_at_now=start_at_now,
            limit=limit,
            requested=requested,
            card=_room_card(conn, scope),
            skipped=None,
            count_retained=False,
        )
    if key == _OBJECT_POSITION:
        return check_stream_pull(
            family=family,
            name=name,
            scope=scope,
            cursor=cursor,
            start_at_now=start_at_now,
            limit=limit,
            requested=requested,
            card=_object_card(conn, scope),
            skipped=None,
            count_retained=False,
        )
    raise PullError("stream_not_stored")
