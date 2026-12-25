class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_TIERS = ("local_dev", "self_hosted", "distributable")
_CLASSES = ("manifest_only", "executable")


def _as_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    return value


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_trust(
    *,
    plugin_id,
    trust_tier,
    execution_class,
    signed=False,
    marked_untrusted=False,
    cross_node_governance=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(plugin_id, str) or not plugin_id:
        raise ObservationError("bad_plugin")
    if not isinstance(trust_tier, str) or trust_tier not in _TIERS:
        raise ObservationError("bad_tier")
    if not isinstance(execution_class, str) or execution_class not in _CLASSES:
        raise ObservationError("bad_class")
    signed_flag = _as_bool(signed)
    marked = _as_bool(marked_untrusted)
    if trust_tier == "local_dev":
        if not marked:
            raise ObservationError("unmarked")
    elif trust_tier in ("self_hosted", "distributable"):
        if not signed_flag:
            raise ObservationError("unsigned")
    _refuse_flag(cross_node_governance, "deferred")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_trust",
        "readable": True,
        "stored": False,
        "default": execution_class == "manifest_only",
        "escalated": execution_class == "executable",
        "local_only": True,
        "tier": trust_tier,
        "plugin_id": plugin_id,
    }
