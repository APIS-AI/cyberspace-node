"""Consent requests: a generic ask, not a payment and not a stored grant."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_request import RequestError, check_request


def _code(caught: pytest.ExceptionInfo[RequestError]) -> str:
    return caught.value.code


def _pending(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "request_id": "req-1",
        "request_kind": "group.membership",
        "sender_identity_id": "alice",
        "recipient_identity_id": "bob",
        "subject_kind": "group",
        "subject_ref": "group-builders",
        "request_state": "pending",
        "payload_summary": "",
    }
    fields.update(overrides)
    return fields


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "request"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["collects_fee"] is False
    assert "signature" not in result
    assert "balance" not in result


def test_pending_group_membership_request() -> None:
    result = check_request(
        request_id="req-1",
        request_kind="group.membership",
        sender_identity_id="alice",
        recipient_identity_id="bob",
        subject_kind="group",
        subject_ref="group-builders",
    )
    assert result == {
        "kind": "request",
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "collects_fee": False,
        "request_id": "req-1",
        "sender_identity_id": "alice",
        "recipient_identity_id": "bob",
        "request_kind": "group.membership",
        "subject_kind": "group",
        "subject_ref": "group-builders",
        "request_state": "pending",
        "payload_summary": "",
    }


def test_friend_request() -> None:
    result = check_request(
        request_id="req-2",
        request_kind="friend.request",
        sender_identity_id="alice",
        recipient_identity_id="bob",
        subject_kind="identity",
        subject_ref="bob",
        payload_summary="friend",
    )
    _quiet(result)
    assert result["request_kind"] == "friend.request"
    assert result["subject_kind"] == "identity"
    assert result["subject_ref"] == "bob"
    assert result["payload_summary"] == "friend"
    assert result["request_state"] == "pending"


@pytest.mark.parametrize(
    ("request_kind", "subject_kind", "subject_ref"),
    [
        ("room.invite", "room", "room-public"),
        ("teleport.offer", "position", "pos-9"),
        ("stream.open", "stream", "stream-7"),
        ("plugin.access_offer", "plugin", "plugin-map"),
        ("custom.later", "room", "room-1"),
    ],
)
def test_request_kind_stays_open(request_kind: str, subject_kind: str, subject_ref: str) -> None:
    result = check_request(**_pending(
        request_kind=request_kind,
        subject_kind=subject_kind,
        subject_ref=subject_ref,
    ))
    _quiet(result)
    assert result["request_kind"] == request_kind
    assert result["subject_kind"] == subject_kind
    assert result["subject_ref"] == subject_ref


@pytest.mark.parametrize("request_state", ["pending", "accepted", "declined", "expired", "revoked"])
def test_each_state(request_state: str) -> None:
    result = check_request(**_pending(request_state=request_state))
    _quiet(result)
    assert result["request_state"] == request_state


@pytest.mark.parametrize(
    "field",
    [
        "request_id",
        "request_kind",
        "sender_identity_id",
        "recipient_identity_id",
        "subject_kind",
        "subject_ref",
    ],
)
def test_omitted_id_is_id_missing(field: str) -> None:
    fields = _pending()
    fields.pop(field)
    with pytest.raises(RequestError) as caught:
        check_request(**fields)
    assert _code(caught) == "id_missing"


@pytest.mark.parametrize(
    "field",
    [
        "request_id",
        "sender_identity_id",
        "recipient_identity_id",
        "subject_kind",
        "subject_ref",
    ],
)
def test_empty_id_is_id_missing(field: str) -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(**{field: ""}))
    assert _code(caught) == "id_missing"


def test_empty_request_kind_is_kind_missing() -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(request_kind=""))
    assert _code(caught) == "kind_missing"


@pytest.mark.parametrize("request_state", ["", "invited", "cancelled", None])
def test_bad_state(request_state: object) -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(request_state=request_state))
    assert _code(caught) == "bad_state"


@pytest.mark.parametrize("subject_kind", ["parcel", "payment", "Group"])
def test_bad_subject(subject_kind: str) -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(subject_kind=subject_kind))
    assert _code(caught) == "bad_subject"


def test_payment_is_not_a_request() -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(request_kind="payment"))
    assert _code(caught) == "not_a_payment"


def test_collects_fee() -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(collects_fee=True))
    assert _code(caught) == "collects_fee"


def test_governance_covers() -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(governance_already=True))
    assert _code(caught) == "governance_covers"


def test_public_act() -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(ordinary_public=True))
    assert _code(caught) == "public_act"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ],
)
def test_money_flags(flag: str, code: str) -> None:
    with pytest.raises(RequestError) as caught:
        check_request(**_pending(**{flag: True}))
    assert _code(caught) == code


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_request("req-1")  # type: ignore[misc]
