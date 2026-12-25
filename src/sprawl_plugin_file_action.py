"""Observe one files.read, files.write, or files.list action.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
The permission is files.external and the scope is owner_files. The
directory comes from a root the owner stored. The plugin does not send
the host path, and the result does not return one. A relative path is
the same shape the client confines to that root. A write needs write
access. These actions are not delegable. This check does not read or
write a file, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset({"files.read", "files.write", "files.list"})
_ROOT_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
)
_MAX_BODY = 1024 * 1024
_MAX_DEPTH = 16


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _root(value: object) -> str:
    if type(value) is not str or value.strip() == "":
        raise ObservationError("root_rejected")
    if len(value) > 64 or any(ch not in _ROOT_CHARS for ch in value):
        raise ObservationError("root_not_granted")
    return value


def _relative(value: object, *, allow_empty: bool) -> str:
    if type(value) is not str:
        raise ObservationError("path_rejected")
    if value == "":
        if allow_empty:
            return ""
        raise ObservationError("path_rejected")
    if len(value) > 512 or value.startswith("/") or value.startswith("\\") or "\\" in value:
        raise ObservationError("path_rejected")
    if "\x00" in value or any(ord(ch) < 32 for ch in value):
        raise ObservationError("path_rejected")
    parts = value.split("/")
    if len(parts) > _MAX_DEPTH:
        raise ObservationError("path_rejected")
    for part in parts:
        if part in {"", ".", ".."} or len(part) > 255:
            raise ObservationError("path_rejected")
    return value


def _body(value: object) -> int:
    if type(value) is str:
        payload = value.encode("utf-8")
    elif type(value) in (bytes, bytearray):
        payload = bytes(value)
    else:
        raise ObservationError("request_rejected")
    if len(payload) > _MAX_BODY:
        raise ObservationError("file_too_large")
    return len(payload)


def check_plugin_file_action(
    *,
    action_id: str,
    root: str,
    path: str = "",
    body: object = None,
    owner_scope: bool = True,
    granted: bool = True,
    access: str = "read",
    returns_path: bool = False,
    performs: bool = False,
    delegates: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one file action. Nothing is read and nothing is written."""
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("not_listed")
    name = _root(root)
    relative = _relative(path, allow_empty=action_id == "files.list")
    size = 0
    if action_id == "files.write":
        size = _body(body)
    elif body is not None:
        raise ObservationError("schema_rejected")
    if _bool(owner_scope, "owner_scope") is False:
        raise ObservationError("file_scope_denied")
    if _bool(granted, "granted") is False:
        raise ObservationError("root_not_granted")
    if type(access) is not str or access not in {"read", "write"}:
        raise ObservationError("access_denied")
    if action_id == "files.write" and access != "write":
        raise ObservationError("access_denied")
    _refuse(returns_path, "returns_path", "returns_path")
    _refuse(performs, "performs", "does_not_perform")
    _refuse(delegates, "delegates", "not_delegable")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_file_action",
        "readable": True,
        "stored": False,
        "performed": False,
        "returns_path": False,
        "delegable": False,
        "joins": False,
        "action_id": action_id,
        "permission_id": "files.external",
        "scope": "owner_files",
        "root": name,
        "path": relative,
        "access": access,
        "body_bytes": size,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
