import pytest


def _load():
    path = __file__.rsplit("/", 1)[0].rsplit("/", 1)[0] + "/sprawl_skeleton_portal_result.py"
    ns = {}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


def _raise(code, **kwargs):
    mod = _load()
    with pytest.raises(mod["ObservationError"]) as exc:
        mod["check_skeleton_portal_result"](**kwargs)
    assert exc.value.code == code
    assert isinstance(exc.value, Exception)


def test_inspect_room_portals():
    mod = _load()
    got = mod["check_skeleton_portal_result"](operation="inspect_room_portals")
    assert got == {"accepted": True, "operation": "inspect_room_portals"}


def test_create_pair():
    mod = _load()
    got = mod["check_skeleton_portal_result"](operation="create_pair")
    assert got == {"accepted": True, "operation": "create_pair", "usable": False}
    got = mod["check_skeleton_portal_result"](
        operation="create_pair", both_ends_placed=True
    )
    assert got == {"accepted": True, "operation": "create_pair", "usable": False}


def test_place_end():
    mod = _load()
    got = mod["check_skeleton_portal_result"](operation="place_end")
    assert got == {"accepted": True, "operation": "place_end", "usable": False}
    got = mod["check_skeleton_portal_result"](
        operation="place_end", both_ends_placed=False
    )
    assert got["usable"] is False


def test_place_end_usable():
    mod = _load()
    got = mod["check_skeleton_portal_result"](
        operation="place_end", both_ends_placed=True
    )
    assert got == {"accepted": True, "operation": "place_end", "usable": True}


def test_update_access():
    mod = _load()
    got = mod["check_skeleton_portal_result"](operation="update_access")
    assert got == {"accepted": True, "operation": "update_access"}


def test_reject_invalid():
    mod = _load()
    got = mod["check_skeleton_portal_result"](operation="reject_invalid")
    assert got == {"accepted": True, "operation": "reject_invalid"}


def _traverse(**overrides):
    kwargs = {
        "operation": "traverse",
        "destination_room": "room-b",
        "destination_anchor": "anchor-b",
        "source_portal": "portal-a",
        "destination_portal": "portal-b",
        "rule_applied": False,
    }
    kwargs.update(overrides)
    return kwargs


def test_traverse_rule_applied_false():
    mod = _load()
    got = mod["check_skeleton_portal_result"](**_traverse(rule_applied=False))
    assert got == {
        "accepted": True,
        "operation": "traverse",
        "destination_room": "room-b",
        "destination_anchor": "anchor-b",
        "source_portal": "portal-a",
        "destination_portal": "portal-b",
        "rule_applied": False,
    }


def test_traverse_rule_applied_true():
    mod = _load()
    got = mod["check_skeleton_portal_result"](
        **_traverse(rule_applied=True, both_ends_placed=False)
    )
    assert got["accepted"] is True
    assert got["operation"] == "traverse"
    assert got["rule_applied"] is True
    assert got["destination_room"] == "room-b"
    assert got["destination_anchor"] == "anchor-b"
    assert got["source_portal"] == "portal-a"
    assert got["destination_portal"] == "portal-b"


def test_answer_missing():
    for key in (
        "destination_room",
        "destination_anchor",
        "source_portal",
        "destination_portal",
        "rule_applied",
    ):
        _raise("answer_missing", **_traverse(**{key: None}))
        if key != "rule_applied":
            _raise("answer_missing", **_traverse(**{key: ""}))
    _raise("answer_missing", operation="traverse")


def test_economy_refused():
    _raise("economy_refused", operation="inspect_room_portals", fee="1")
    _raise("economy_refused", operation="create_pair", fee="lamports")
    _raise("economy_refused", operation="no-such-op", fee="balance")
    _raise("economy_refused", **_traverse(fee="0"))
    _raise("economy_refused", operation="traverse", fee="")


def test_op_unknown():
    _raise("op_unknown", operation="teleport")
    _raise("op_unknown", operation="")


def test_positional_type_error():
    mod = _load()
    with pytest.raises(TypeError):
        mod["check_skeleton_portal_result"]("traverse")
