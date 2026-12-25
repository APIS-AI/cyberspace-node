"""Observe one unmeasured viewport label.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 4 and 8.6.
A checkpoint name and a latent size may be written down as labels. They are
not the scaffold contract. The scaffold id stays when the name changes.
Requiring the name or the size is refused. A measured figure is refused.
This check does not run the model. It writes nothing, stores nothing, calls
no Solana, keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _label(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("bad_label")


def _side(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int or value <= 0:
        raise ObservationError("bad_latent")
    return value


def check_scaffold_label(
    *,
    node_id: str,
    scaffold_id: str,
    checkpoint: str | None = None,
    latent_width: int | None = None,
    latent_height: int | None = None,
    other_scaffold_id: str | None = None,
    contract_name: bool = False,
    contract_latent: bool = False,
    changes_scaffold: bool = False,
    measured: bool = False,
    runs: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one label. The name is not the contract."""
    node = _present_id(node_id)
    scaffold = _present_id(scaffold_id)
    name = _label(checkpoint)
    width = _side(latent_width)
    height = _side(latent_height)
    if (width is None) != (height is None):
        raise ObservationError("bad_latent")
    other: str | None = None
    if other_scaffold_id is not None:
        other = _present_id(other_scaffold_id)
        if other != scaffold:
            raise ObservationError("leaves_the_scaffold")
    if type(contract_name) is not bool:
        raise ObservationError("not_the_contract")
    _refuse_when_true(contract_name, "not_the_contract")
    if type(contract_latent) is not bool:
        raise ObservationError("not_the_contract")
    _refuse_when_true(contract_latent, "not_the_contract")
    if type(changes_scaffold) is not bool:
        raise ObservationError("leaves_the_scaffold")
    _refuse_when_true(changes_scaffold, "leaves_the_scaffold")
    if type(measured) is not bool:
        raise ObservationError("unmeasured")
    _refuse_when_true(measured, "unmeasured")
    if type(runs) is not bool:
        raise ObservationError("does_not_run")
    _refuse_when_true(runs, "does_not_run")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_label",
        "readable": True,
        "stored": False,
        "joins": False,
        "measured": False,
        "contract_name": False,
        "contract_latent": False,
        "changes_scaffold": False,
        "runs": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "scaffold_id": scaffold,
        "checkpoint": name,
        "latent_width": width,
        "latent_height": height,
        "other_scaffold_id": other,
    }
