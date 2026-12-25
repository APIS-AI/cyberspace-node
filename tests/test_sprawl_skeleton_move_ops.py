def _load():
    path = __file__.rsplit("/", 1)[0].rsplit("/", 1)[0] + "/sprawl_skeleton_move_ops.py"
    ns = {}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


def _accepted(operation):
    return {"accepted": True, "operation": operation}


def _refuse(code, **kwargs):
    mod = _load()
    try:
        mod["check_skeleton_move_ops"](**kwargs)
    except mod["ObservationError"] as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
        return
    raise AssertionError(code)


def test_inspect_state_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="inspect_state")
    assert got == _accepted("inspect_state")
    got = mod["check_skeleton_move_ops"](operation="inspect_state", form="delta")
    assert got == _accepted("inspect_state")


def test_resolve_room_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="resolve_room")
    assert got == _accepted("resolve_room")
    got = mod["check_skeleton_move_ops"](operation="resolve_room", form="nope")
    assert got == _accepted("resolve_room")


def test_reject_invalid_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="reject_invalid")
    assert got == _accepted("reject_invalid")
    got = mod["check_skeleton_move_ops"](operation="reject_invalid", form="portal")
    assert got == _accepted("reject_invalid")


def test_move_intent_delta_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="move_intent", form="delta")
    assert got == _accepted("move_intent")


def test_move_intent_absolute_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="move_intent", form="absolute")
    assert got == _accepted("move_intent")


def test_portal_intent_accepts():
    mod = _load()
    got = mod["check_skeleton_move_ops"](operation="portal_intent", form="portal")
    assert got == _accepted("portal_intent")


def test_form_missing():
    _refuse("form_missing", operation="move_intent")
    _refuse("form_missing", operation="move_intent", form=None)
    _refuse("form_missing", operation="portal_intent")
    _refuse("form_missing", operation="portal_intent", form=None)


def test_form_unknown():
    _refuse("form_unknown", operation="move_intent", form="warp")
    _refuse("form_unknown", operation="portal_intent", form="warp")


def test_form_mismatch_portal_on_move_intent():
    _refuse("form_mismatch", operation="move_intent", form="portal")


def test_form_mismatch_move_forms_on_portal_intent():
    _refuse("form_mismatch", operation="portal_intent", form="delta")
    _refuse("form_mismatch", operation="portal_intent", form="absolute")


def test_op_unknown():
    _refuse("op_unknown", operation="teleport")
    _refuse("op_unknown", operation="move")


def test_op_missing():
    _refuse("op_missing", operation="")


def test_positional_type_error():
    mod = _load()
    try:
        mod["check_skeleton_move_ops"]("inspect_state")
    except TypeError:
        return
    raise AssertionError("TypeError")
