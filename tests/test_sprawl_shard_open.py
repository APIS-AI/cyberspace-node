import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_shard_open import ObservationError, check_shard_open


def _open(question):
    return {
        "kind": "shard_open",
        "readable": True,
        "stored": False,
        "open": True,
        "question": question,
    }


def test_sharing_stays_open():
    assert check_shard_open(question="sharing") == _open("sharing")


def test_signing_stays_open():
    assert check_shard_open(question="signing") == _open("signing")


def test_gpu_class_stays_open():
    assert check_shard_open(question="gpu_class") == _open("gpu_class")


def test_partial_render_stays_open():
    assert check_shard_open(question="partial_render") == _open("partial_render")


def _raises(code, **kwargs):
    question = kwargs.pop("question", "sharing")
    with pytest.raises(ObservationError) as caught:
        check_shard_open(question=question, **kwargs)
    assert caught.value.code == code


def test_sharing_closed():
    _raises("sharing_on", question="sharing", enabled=True)


def test_signing_closed():
    _raises("signing_on", question="signing", enabled=True)


def test_gpu_class_closed():
    _raises("closed_question", question="gpu_class", enabled=True)


def test_partial_render_closed():
    _raises("closed_question", question="partial_render", enabled=True)


def test_bad_question():
    _raises("bad_question", question="budget")
    _raises("bad_question", question="")
    _raises("bad_question", question=None)


def test_schema_locked():
    _raises("schema_locked", schema_locked=True)


def test_class_budget():
    _raises("class_budget", question="gpu_class", used_for_budget=True)


def test_partial_render_in_scope():
    _raises("in_scope", question="partial_render", in_scope=True)


def test_holds_sol():
    _raises("holds_sol", holds_sol=True)


def test_writes_balance():
    _raises("writes_balance", writes_balance=True)


def test_routes_sol():
    _raises("routes_sol", routes_sol=True)


def test_dishonest_claim():
    for flag in (
        "enabled",
        "used_for_budget",
        "in_scope",
        "schema_locked",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ):
        _raises("dishonest_claim", **{flag: "yes"})


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_shard_open("sharing")
