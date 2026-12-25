"""Observe the handoff from the scaffold to one viewport.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.2.
The scaffold hands over geometry and a stable id per primitive, at the
resolution the viewport asked for. The viewport resamples into its own grid.
A later checkpoint leaves the scaffold alone. Ids have to be wide enough for
the room. The 864 by 480 grid is not the scaffold contract. This check does
not rasterize. It writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not import the node runtime.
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


def _positive(value: object, code: str) -> int:
    if type(value) is not int or value <= 0:
        raise ObservationError(code)
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_handoff(
    *,
    node_id: str,
    viewport_id: str,
    primitive_id: str,
    asked_width: int,
    asked_height: int,
    primitive_count: int,
    id_width: int,
    viewport: str,
    grid_width: int | None = None,
    grid_height: int | None = None,
    fixes_grid: bool = False,
    mask_on_scaffold: bool = False,
    changes_scaffold: bool = False,
    rasterizes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one handoff. The scaffold stays. The viewport resamples."""
    node = _present_id(node_id)
    viewport_name = _present_id(viewport_id)
    primitive = _present_id(primitive_id)
    width = _positive(asked_width, "bad_resolution")
    height = _positive(asked_height, "bad_resolution")
    count = _positive(primitive_count, "bad_count")
    wide = _positive(id_width, "ids_too_narrow")
    kind = _present_id(viewport)
    if wide < count:
        raise ObservationError("ids_too_narrow")
    if (grid_width is None) != (grid_height is None):
        raise ObservationError("bad_grid")
    grid_w: int | None = None
    grid_h: int | None = None
    if grid_width is not None:
        grid_w = _positive(grid_width, "bad_grid")
        grid_h = _positive(grid_height, "bad_grid")
    if type(fixes_grid) is not bool:
        raise ObservationError("not_the_contract")
    _refuse_when_true(fixes_grid, "not_the_contract")
    if type(mask_on_scaffold) is not bool:
        raise ObservationError("viewport_packs")
    _refuse_when_true(mask_on_scaffold, "viewport_packs")
    if type(changes_scaffold) is not bool:
        raise ObservationError("leaves_the_scaffold")
    _refuse_when_true(changes_scaffold, "leaves_the_scaffold")
    if type(rasterizes) is not bool:
        raise ObservationError("does_not_rasterize")
    _refuse_when_true(rasterizes, "does_not_rasterize")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_handoff",
        "readable": True,
        "stored": False,
        "joins": False,
        "resamples": grid_w is not None,
        "fixes_grid": False,
        "mask_on_scaffold": False,
        "changes_scaffold": False,
        "rasterizes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewport_id": viewport_name,
        "primitive_id": primitive,
        "asked_width": width,
        "asked_height": height,
        "primitive_count": count,
        "id_width": wide,
        "viewport": kind,
        "grid_width": grid_w,
        "grid_height": grid_h,
    }
