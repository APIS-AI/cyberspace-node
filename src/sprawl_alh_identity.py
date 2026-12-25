class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


_SCOPES = ("creator_key", "manifest", "backend", "family")


def check_alh_identity(
    *,
    manifest_hash,
    portable_hash,
    backend_hash,
    creator_key_id,
    bundle_version,
    presented,
    executed,
    rejected,
    revoked,
    scope,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(manifest_hash, "bad_identity")
    _nonempty_text(portable_hash, "bad_identity")
    _nonempty_text(backend_hash, "bad_identity")
    _nonempty_text(creator_key_id, "bad_identity")
    _nonempty_text(bundle_version, "bad_identity")
    _require_bool(presented)
    _require_bool(executed)
    _require_bool(rejected)
    _require_bool(revoked)
    if scope not in _SCOPES:
        raise ObservationError("bad_scope")
    if not presented and not executed and not rejected:
        raise ObservationError("no_artifact")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "alh_identity",
        "readable": True,
        "stored": False,
        "answered": True,
        "revoked": revoked,
        "scope": scope,
        "manifest_hash": manifest_hash,
    }
