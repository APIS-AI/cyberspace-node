import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_private_transport import (
    ObservationError,
    check_private_transport,
)


def _valid(**overrides):
    payload = {
        "traffic": "public_chat",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_private_transport(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_private_transport(**_valid())
    assert result == {
        "kind": "private_transport",
        "readable": True,
        "stored": False,
        "carries_private": False,
        "traffic": "public_chat",
    }


def test_presence():
    result = check_private_transport(**_valid(traffic="presence"))
    assert result["traffic"] == "presence"
    assert result["stored"] is False
    assert result["carries_private"] is False


def test_movement():
    result = check_private_transport(**_valid(traffic="movement"))
    assert result["traffic"] == "movement"
    assert result["readable"] is True


def test_membership():
    result = check_private_transport(**_valid(traffic="membership"))
    assert result["traffic"] == "membership"


def test_public_object():
    result = check_private_transport(**_valid(traffic="public_object"))
    assert result["traffic"] == "public_object"


def test_direct_message():
    _expect("kernel_dm", traffic="direct_message")


def test_whisper():
    _expect("kernel_dm", traffic="whisper")


def test_private_mail():
    _expect("kernel_dm", traffic="private_mail")


def test_private_media():
    _expect("kernel_dm", traffic="private_media")


def test_kernel_dm():
    _expect("kernel_dm", kernel_dm=True)


def test_bad_traffic():
    _expect("kernel_dm", traffic="discord")


def test_hold_mail():
    _expect("hold_mail", hold_mail=True)


def test_frozen_surface():
    _expect("frozen_surface", frozen_surface=True)


def test_picked_format():
    _expect("picked_format", picked_format=True)


def test_plaintext_wrap():
    _expect("plaintext_wrap", plaintext_wrap=True)


def test_mark_consumed():
    _expect("mark_consumed_unscoped", mark_consumed=True)


def test_plugin_starts_process():
    _expect("plugin_starts_process", plugin_starts_process=True)


def test_core_dm_tool():
    _expect("core_dm_tool", core_dm_tool=True)


def test_default_dm_sub():
    _expect("default_dm_sub", default_dm_sub=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_dishonest_claim_traffic_flag():
    _expect("dishonest_claim", kernel_dm="yes")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_private_transport("public_chat")
