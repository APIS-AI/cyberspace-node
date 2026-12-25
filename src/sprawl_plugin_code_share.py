"""Observe one share of owned plugin code as a room artifact.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 16.
An owner or an author may place a source bundle into a room artifact.
A human or an agent may inspect it. Read, write, and lock are explicit.
Room presence does not grant them. The share does not make the plugin
public and does not drop the owner. One writer holds the lock. This check
does not place the bundle and does not take the lock. It writes nothing,
stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ROLES = frozenset({"owner", "author"})
_PERMISSIONS = frozenset({"read", "write", "lock"})
_INSPECTORS = frozenset({"human", "agent"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _author(role: str, author_id: object) -> str | None:
    if role == "owner":
        if author_id is not None:
            raise ObservationError("author_not_on_this_place")
        return None
    if type(author_id) is not str or author_id == "":
        raise ObservationError("author_missing")
    return author_id


def check_plugin_code_share(
    *,
    plugin_id: str,
    owner_id: str,
    room_id: str,
    artifact_id: str,
    placer_role: str,
    placer_id: str,
    collaborator_id: str,
    inspector: str,
    permission: str,
    source_bundle: bool,
    owned: bool,
    ordinary_artifact: bool,
    single_writer: bool,
    many_collaborators: bool,
    other_writer: bool,
    author_id: str | None = None,
    presence_implies_permission: bool = False,
    made_public: bool = False,
    unowned: bool = False,
    copies_private_store: bool = False,
    places: bool = False,
    locks: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one share. The bundle stays owned. Nothing is placed."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    owner = _present_id(owner_id, "owner_id_missing")
    room = _present_id(room_id, "room_id_missing")
    artifact = _present_id(artifact_id, "artifact_id_missing")
    placer = _present_id(placer_id, "placer_id_missing")
    collaborator = _present_id(collaborator_id, "collaborator_id_missing")
    if type(placer_role) is not str or placer_role not in _ROLES:
        raise ObservationError("bad_role")
    if type(permission) is not str or permission not in _PERMISSIONS:
        raise ObservationError("bad_permission")
    if type(inspector) is not str or inspector not in _INSPECTORS:
        raise ObservationError("bad_inspector")
    author = _author(placer_role, author_id)
    if placer_role == "owner" and placer != owner:
        raise ObservationError("not_the_placer")
    if placer_role == "author" and placer != author:
        raise ObservationError("not_the_placer")
    if collaborator == owner:
        raise ObservationError("owner_already")
    if collaborator == placer:
        raise ObservationError("not_a_collaborator")
    _require(source_bundle, "source_bundle", "not_the_bundle")
    _require(owned, "owned", "not_owned")
    _require(ordinary_artifact, "ordinary_artifact", "ordinary_artifact")
    _require(single_writer, "single_writer", "single_writer")
    many = _bool(many_collaborators, "many_collaborators")
    second = _bool(other_writer, "other_writer")
    if permission != "read" and second is True:
        raise ObservationError("single_writer")
    _refuse(presence_implies_permission, "presence_implies_permission", "presence_not_permission")
    _refuse(made_public, "made_public", "made_public")
    _refuse(unowned, "unowned", "unowned")
    _refuse(copies_private_store, "copies_private_store", "store_stays")
    _refuse(places, "places", "does_not_place")
    _refuse(locks, "locks", "does_not_lock")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_code_share",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "places": False,
        "locks": False,
        "plugin_id": plugin,
        "owner_id": owner,
        "room_id": room,
        "artifact_id": artifact,
        "placer_role": placer_role,
        "placer_id": placer,
        "author_id": author,
        "collaborator_id": collaborator,
        "inspector": inspector,
        "permission": permission,
        "source_bundle": True,
        "owned": True,
        "made_public": False,
        "unowned": False,
        "ordinary_artifact": True,
        "single_writer": True,
        "many_collaborators": many,
        "other_writer": second,
        "presence_implies_permission": False,
        "copies_private_store": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
