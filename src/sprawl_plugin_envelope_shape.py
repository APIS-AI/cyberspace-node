"""Observe the request and response envelope fields.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 6.1 and 6.2.
A request names type request, a request_id, an op, and a params object.
A success names that same request_id, ok true, and a result object, and
it carries no error. An error names ok false, error.code, and
error.message, and it carries no result. The id, the params, the result,
and the message are not kept. An event stays in
node/sprawl_plugin_envelope.py. This check does not send the envelope.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(field)
    if value is True:
        raise ObservationError(code)


def _flags(
    *,
    sends: bool,
    stores_body: bool,
    joins: bool,
    holds_sol: bool,
    writes_balance: bool,
    routes_sol: bool,
) -> None:
    _refuse(sends, "sends", "does_not_send")
    _refuse(stores_body, "stores_body", "does_not_store")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")


def _request_only(
    *,
    ok: object,
    result: object,
    error_code: object,
    error_message: object,
) -> None:
    if (
        ok is not None
        or result is not None
        or error_code != ""
        or error_message != ""
    ):
        raise ObservationError("not_a_response")


def _response_only(*, op: object, params: object) -> None:
    if op != "" or params is not None:
        raise ObservationError("not_a_request")


def check_plugin_envelope_shape(
    *,
    envelope_type: str,
    request_id: str,
    op: str = "",
    params: object = None,
    ok: object = None,
    result: object = None,
    error_code: object = "",
    error_message: object = "",
    sends: bool = False,
    stores_body: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one request or one response. The body stays unread."""
    if envelope_type == "event":
        raise ObservationError("not_this_shape")
    if type(envelope_type) is not str or envelope_type not in {"request", "response"}:
        raise ObservationError("bad_type")
    _present(request_id, "request_id_missing")
    request = envelope_type == "request"
    if request:
        named = _present(op, "op_missing")
        if params is None:
            raise ObservationError("params_missing")
        if type(params) is not dict:
            raise ObservationError("params")
        _request_only(
            ok=ok,
            result=result,
            error_code=error_code,
            error_message=error_message,
        )
        form = "request"
        code = ""
    else:
        _response_only(op=op, params=params)
        if ok is None:
            raise ObservationError("ok_missing")
        if type(ok) is not bool:
            raise ObservationError("ok")
        if ok is True:
            if error_code != "" or error_message != "":
                raise ObservationError("error_on_success")
            if result is None:
                raise ObservationError("result_missing")
            if type(result) is not dict:
                raise ObservationError("result")
            form = "success"
            code = ""
        else:
            if result is not None:
                raise ObservationError("result_on_error")
            code = _present(error_code, "error_code_missing")
            _present(error_message, "error_message_missing")
            form = "error"
        named = ""
    _flags(
        sends=sends,
        stores_body=stores_body,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    return {
        "kind": "plugin_envelope_shape",
        "readable": True,
        "stored": False,
        "joins": False,
        "sent": False,
        "envelope_type": "request" if request else "response",
        "form": form,
        "op": named,
        "params_present": request,
        "result_present": form == "success",
        "error_code": code,
        "correlated": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
