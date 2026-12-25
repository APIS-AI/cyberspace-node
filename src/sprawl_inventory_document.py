"""Observe the document inventory type as a named, unbuilt plugin.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
A document is the first inventory type. The package is
client/plugins/packages/document. The empty template is blank text, and the
editor is one text field. Turning the package on is a separate step from
having the package. This check does not create the package. It writes nothing,
stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations

_PACKAGE = "client/plugins/packages/document"


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _flag(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_document(
    *,
    plugin_id: str,
    definition_id: str,
    package_path: str,
    template_text: str,
    editor: str,
    installed: bool,
    enabled: bool,
    creates_package: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the document type. The package stays unbuilt."""
    plugin = _present_id(plugin_id)
    definition = _present_id(definition_id)
    if type(package_path) is not str or package_path != _PACKAGE:
        raise ObservationError("package_path")
    if type(template_text) is not str or template_text != "":
        raise ObservationError("blank_template")
    if type(editor) is not str or editor != "text":
        raise ObservationError("one_field")
    present = _flag(installed, "not_installed")
    turned_on = _flag(enabled, "plugin_off")
    if turned_on and not present:
        raise ObservationError("not_installed")
    _refuse_when_true(creates_package, "unbuilt")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_document",
        "readable": True,
        "stored": False,
        "joins": False,
        "built": False,
        "installed": present,
        "enabled": present and turned_on,
        "template_text": "",
        "editor": "text",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "definition_id": definition,
        "package_path": _PACKAGE,
    }
