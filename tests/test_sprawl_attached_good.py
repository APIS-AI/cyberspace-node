"""Attached-good refusals, each accepted type, and each accepted state."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_attached_good import AttachedGoodError, check_attached_good


_GOOD_TYPES = ("shard", "essence", "executable", "recipe", "document")
_GOOD_STATES = ("active", "suspended", "consumed")


def _accept(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "attached_good_id": "good-1",
        "attached_good_type": "shard",
        "issuer_subject_id": "issuer-1",
        "payload_ref": "payload-1",
        "good_state": "active",
        "is_item_instance": False,
        "visible_only_when_attached": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    fields.update(overrides)
    return check_attached_good(**fields)


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(AttachedGoodError) as caught:
        _accept(**overrides)
    assert caught.value.code == code


def test_empty_attached_good_id() -> None:
    _refuses("id_missing", attached_good_id="")


def test_non_string_attached_good_id() -> None:
    _refuses("id_missing", attached_good_id=None)


def test_empty_issuer_subject_id() -> None:
    _refuses("id_missing", issuer_subject_id="")


def test_non_string_issuer_subject_id() -> None:
    _refuses("id_missing", issuer_subject_id=1)


def test_empty_payload_ref() -> None:
    _refuses("id_missing", payload_ref="")


def test_non_string_payload_ref() -> None:
    _refuses("id_missing", payload_ref=b"payload-1")


def test_license_fragment_is_not_a_type() -> None:
    _refuses("bad_type", attached_good_type="license_fragment")


def test_other_bad_type() -> None:
    _refuses("bad_type", attached_good_type="item_instance")


def test_non_string_type() -> None:
    _refuses("bad_type", attached_good_type=None)


def test_bad_state() -> None:
    _refuses("bad_state", good_state="detached")


def test_non_string_state() -> None:
    _refuses("bad_state", good_state=0)


def test_item_instance_true() -> None:
    _refuses("not_an_item", is_item_instance=True)


def test_item_instance_non_bool() -> None:
    _refuses("not_an_item", is_item_instance="false")


def test_hidden_good() -> None:
    _refuses("hidden_good", visible_only_when_attached=True)


def test_hidden_good_non_bool() -> None:
    _refuses("hidden_good", visible_only_when_attached=None)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_holds_sol_non_bool() -> None:
    _refuses("holds_sol", holds_sol=1)


def test_server_balance() -> None:
    _refuses("server_balance", writes_balance=True)


def test_server_balance_non_bool() -> None:
    _refuses("server_balance", writes_balance="no")


@pytest.mark.parametrize("attached_good_type", _GOOD_TYPES)
def test_accepted_type(attached_good_type: str) -> None:
    result = _accept(
        attached_good_id="good-" + attached_good_type,
        attached_good_type=attached_good_type,
        issuer_subject_id="issuer-" + attached_good_type,
        payload_ref="payload-" + attached_good_type,
    )
    assert result == {
        "kind": "attached_good",
        "event": "attached_good.recorded",
        "attached_good_id": "good-" + attached_good_type,
        "attached_good_type": attached_good_type,
        "issuer_subject_id": "issuer-" + attached_good_type,
        "payload_ref": "payload-" + attached_good_type,
        "good_state": "active",
        "readable": True,
        "item_deleted": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("good_state", _GOOD_STATES)
def test_accepted_state(good_state: str) -> None:
    result = _accept(good_state=good_state)
    assert result["kind"] == "attached_good"
    assert result["event"] == "attached_good.recorded"
    assert result["good_state"] == good_state
    assert result["readable"] is True
    assert result["item_deleted"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def test_consumed_stays_readable() -> None:
    result = _accept(attached_good_type="document", good_state="consumed")
    assert result["readable"] is True
    assert result["item_deleted"] is False
    assert result["good_state"] == "consumed"
    assert result["attached_good_type"] == "document"


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_attached_good(
            "good-1",
            "shard",
            "issuer-1",
            "payload-1",
            "active",
            False,
            False,
            False,
            False,
        )
