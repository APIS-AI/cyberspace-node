class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_SHAPE = ("node", "thin_client", "inbox", "runtime")


def _require_role(role):
    if role not in ("client", "adapter"):
        raise ObservationError("bad_role")


def _require_shape(shape):
    if not isinstance(shape, (list, tuple)) or tuple(shape) != _SHAPE:
        raise ObservationError("bad_shape")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_client_role(
    *,
    role,
    shape,
    assumes_one_renderer=False,
    assumes_one_media=False,
    assumes_one_world=False,
    assumes_one_economy=False,
    assumes_one_object=False,
    dm_kernel=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
    includes_private_key=False,
):
    _require_role(role)
    _require_shape(shape)
    _refuse_flag(assumes_one_renderer, "one_renderer")
    _refuse_flag(assumes_one_media, "one_media")
    _refuse_flag(assumes_one_world, "one_world")
    _refuse_flag(assumes_one_economy, "one_economy")
    _refuse_flag(assumes_one_object, "one_object")
    _refuse_flag(dm_kernel, "kernel_dm")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    _refuse_flag(includes_private_key, "includes_private_key")
    return {
        "kind": "client_role",
        "readable": True,
        "stored": False,
        "is_world": False,
        "kernel_dm": False,
    }
