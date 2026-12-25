"""Observe one group record.

protocol/specs/SPRAWL_GROUPS_AND_ROLE_GOVERNANCE_SPEC_V1.md sections
Required Group Fields, Default Group Chat, Node Governance Binding,
Default Owner Group, Local Versus Registry-Backed Groups,
Multi-Node Governance Rule, and Final Rule.

A group is core substrate. A local group is free, not portable, and governs
one node. A network group is portable and may name more than one node.
This module writes nothing, keeps no balance, stores no signature, and
does not collect a fee.
"""

from __future__ import annotations


_SCOPES = frozenset({"local", "network"})


class GroupError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _required(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise GroupError(code)
    return value


def _optional(value: object) -> str:
    if value is None:
        return ""
    if type(value) is not str:
        raise GroupError("bad_scope")
    return value


def _scope(value: object) -> str:
    if type(value) is not str or value not in _SCOPES:
        raise GroupError("bad_scope")
    return value


def _nodes(value: object) -> list[str]:
    if value is None:
        return []
    if type(value) is not list:
        raise GroupError("id_missing")
    nodes: list[str] = []
    for item in value:
        if type(item) is not str or item == "":
            raise GroupError("id_missing")
        nodes.append(item)
    return nodes


def _metadata(value: object) -> dict[str, object]:
    if value is None or value == "" or value == {}:
        return {}
    if type(value) is not dict:
        raise GroupError("bad_scope")
    return dict(value)


def _social(value: object) -> str | None:
    if value is None or value == "":
        return None
    if type(value) is not str:
        raise GroupError("bad_scope")
    return value


def _bool(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise GroupError(code)
    return value


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise GroupError(code)
    return None


def check_group(
    *,
    group_id: str = "",
    group_key: str = "",
    group_scope: str = "",
    display_name: str = "",
    owner_identity_id: str = "",
    default_room_id: str = "",
    description: str = "",
    image_url: str = "",
    visibility: str = "",
    status: str = "",
    metadata: object = None,
    node_ids: list[str] | None = None,
    governing: bool = False,
    another_governing: bool = False,
    owner_default: bool = False,
    is_plugin: bool = False,
    social_kind: str | None = None,
    collects_fee: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept one group observation. Nothing is stored and no fee is collected."""
    identity = _required(group_id, "id_missing")
    key = _required(group_key, "id_missing")
    owner = _required(owner_identity_id, "id_missing")
    label = _required(display_name, "name_missing")
    room = _required(default_room_id, "chat_missing")
    scope = _scope(group_scope)
    about = _optional(description)
    image = _optional(image_url)
    shown = _optional(visibility)
    state = _optional(status)
    extra = _metadata(metadata)
    nodes = _nodes(node_ids)
    kind = _social(social_kind)
    governs = _bool(governing, "second_governor")
    other = _bool(another_governing, "second_governor")
    default_owner = _bool(owner_default, "owner_default_scope")
    _refuse(is_plugin, "core_substrate")
    _refuse(collects_fee, "collects_fee")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    if scope == "local" and len(nodes) > 1:
        raise GroupError("local_scope")
    if default_owner and (scope != "local" or len(nodes) != 1):
        raise GroupError("owner_default_scope")
    if (governs or default_owner) and other:
        raise GroupError("second_governor")
    network = scope == "network"
    return {
        "kind": "group",
        "group_id": identity,
        "group_key": key,
        "group_scope": scope,
        "display_name": label,
        "description": about,
        "image_url": image,
        "visibility": shown,
        "status": state,
        "owner_identity_id": owner,
        "default_room_id": room,
        "metadata": extra,
        "node_ids": nodes,
        "has_default_chat": True,
        "free": not network,
        "portable": network,
        "governing": governs or default_owner,
        "owner_default": default_owner,
        "social_kind": kind,
        "core_substrate": True,
        "is_plugin": False,
        "payment_path": "fee_program" if network else None,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "fee_collected": False,
    }
