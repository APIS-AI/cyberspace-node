from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_trade_escrow as escrow


OWNER = "owner-1"
AGENT = "agent-1"


def _move(**overrides: object) -> dict[str, object]:
    payload = {
        "escrow_id": "escrow-1",
        "sale_id": "sale-1",
        "owner_subject_id": OWNER,
        "escrow_agent_subject_id": AGENT,
        "asset_refs": ["chair"],
        "payment_ref": "",
        "from_status": "escrow_offered",
        "to_status": "escrow_opened",
        "custody_subject_id": AGENT,
        "prior_custody": [OWNER],
        "opened_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return escrow.check_escrow_transition(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _move(**overrides)
    except escrow.TradeEscrowError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_open_moves_custody_not_ownership() -> None:
    prior = [OWNER]
    opened = _move(prior_custody=prior)
    assert opened == {
        "kind": "escrow_transition",
        "escrow_id": "escrow-1",
        "sale_id": "sale-1",
        "owner_subject_id": OWNER,
        "escrow_agent_subject_id": AGENT,
        "asset_refs": ("chair",),
        "payment_ref": "",
        "from_status": "escrow_offered",
        "status": "escrow_opened",
        "custody_subject_id": AGENT,
        "custody_history": [OWNER, AGENT],
        "opened_at": 1_000,
        "expires_at": 2_000,
        "event": "market.escrow_opened",
        "funded": False,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
    }
    assert prior == [OWNER]
    assert opened["custody_history"] is not prior
    assert opened["custody_history"][-1] == AGENT
    assert opened["owner_subject_id"] == OWNER
    assert opened["funded"] is False
    _refuses("custody_mismatch", custody_subject_id=OWNER)
    _refuses("payment_stays_empty", payment_ref="pay-1")
    _refuses("same_party", escrow_agent_subject_id=OWNER, custody_subject_id=OWNER)
    _refuses("ownership_stays", transfers_ownership=True)


def test_funded_refuses_sol_in_the_escrow() -> None:
    prior = [OWNER, AGENT]
    funded = _move(
        from_status="escrow_opened",
        to_status="escrow_funded",
        custody_subject_id=AGENT,
        prior_custody=prior,
        payment_ref="pay-ref-1",
    )
    assert funded["kind"] == "escrow_transition"
    assert funded["status"] == "escrow_funded"
    assert funded["event"] == "market.escrow_opened"
    assert funded["funded"] is True
    assert funded["payment_ref"] == "pay-ref-1"
    assert funded["holds_sol"] is False
    assert funded["writes_balance"] is False
    assert funded["owner_subject_id"] == OWNER
    assert funded["custody_subject_id"] == AGENT
    assert funded["custody_history"] == [OWNER, AGENT, AGENT]
    assert funded["custody_history"][-1] == AGENT
    assert prior == [OWNER, AGENT]
    for banned in ("lamports", "principal", "balance", "credit", "sol_in_escrow"):
        assert banned not in funded
    empty_pay = _move(
        from_status="escrow_opened",
        to_status="escrow_funded",
        custody_subject_id=AGENT,
        prior_custody=list(prior),
        payment_ref="",
    )
    assert empty_pay["funded"] is True
    assert empty_pay["payment_ref"] == ""
    assert empty_pay["holds_sol"] is False
    funded_args = {
        "from_status": "escrow_opened",
        "to_status": "escrow_funded",
        "custody_subject_id": AGENT,
        "prior_custody": [OWNER, AGENT],
        "payment_ref": "pay-ref-1",
    }
    _refuses("escrow_holds_sol", holds_sol=True, **funded_args)
    _refuses("escrow_holds_sol", sol_in_escrow=1, **funded_args)
    _refuses("escrow_holds_sol", sol_in_escrow=-1, **funded_args)
    _refuses("escrow_holds_sol", sol_in_escrow=True, **funded_args)
    _refuses("escrow_holds_sol", sol_in_escrow=False, **funded_args)
    _refuses("server_balance", writes_balance=True, **funded_args)
    _refuses("custody_mismatch", custody_subject_id=OWNER, **{
        key: value for key, value in funded_args.items() if key != "custody_subject_id"
    })


def test_release_appends_history_and_does_not_rewrite_it() -> None:
    prior = [OWNER, AGENT, AGENT]
    snapshot = list(prior)
    released = _move(
        from_status="escrow_funded",
        to_status="escrow_released",
        custody_subject_id=OWNER,
        prior_custody=prior,
        payment_ref="pay-ref-1",
    )
    assert released["kind"] == "escrow_transition"
    assert released["status"] == "escrow_released"
    assert released["event"] == "market.escrow_released"
    assert released["owner_subject_id"] == OWNER
    assert released["custody_subject_id"] == OWNER
    assert released["custody_history"] == [OWNER, AGENT, AGENT, OWNER]
    assert released["custody_history"][:-1] == snapshot
    assert released["custody_history"][-1] == released["custody_subject_id"]
    assert released["custody_history"] is not prior
    assert prior == snapshot
    assert released["holds_sol"] is False
    assert released["writes_balance"] is False
    assert released["transfers_ownership"] is False
    assert released["funded"] is False
    _refuses(
        "provenance_rewritten",
        from_status="escrow_funded",
        to_status="escrow_released",
        custody_subject_id=OWNER,
        prior_custody=["", 1],
        payment_ref="pay-ref-1",
        rewrites_history=True,
    )
    assert prior == snapshot
    _refuses(
        "ownership_stays",
        from_status="escrow_funded",
        to_status="escrow_released",
        custody_subject_id=OWNER,
        prior_custody=list(snapshot),
        payment_ref="pay-ref-1",
        transfers_ownership=True,
    )


def test_a_disputed_escrow_keeps_the_agent_as_custodian_and_the_owner_as_owner() -> None:
    prior = [OWNER, AGENT, AGENT]
    disputed = _move(
        from_status="escrow_funded",
        to_status="escrow_disputed",
        custody_subject_id=AGENT,
        prior_custody=prior,
        payment_ref="pay-ref-1",
    )
    assert disputed["kind"] == "escrow_transition"
    assert disputed["status"] == "escrow_disputed"
    assert disputed["event"] == "market.escrow_disputed"
    assert disputed["custody_subject_id"] == AGENT
    assert disputed["escrow_agent_subject_id"] == AGENT
    assert disputed["owner_subject_id"] == OWNER
    assert disputed["custody_history"] == [OWNER, AGENT, AGENT, AGENT]
    assert disputed["custody_history"][-1] == AGENT
    assert disputed["holds_sol"] is False
    assert disputed["writes_balance"] is False
    assert disputed["transfers_ownership"] is False
    assert prior == [OWNER, AGENT, AGENT]
    _refuses(
        "custody_mismatch",
        from_status="escrow_funded",
        to_status="escrow_disputed",
        custody_subject_id=OWNER,
        prior_custody=[OWNER, AGENT, AGENT],
        payment_ref="pay-ref-1",
    )
    _refuses(
        "ownership_stays",
        from_status="escrow_funded",
        to_status="escrow_disputed",
        custody_subject_id=AGENT,
        prior_custody=[OWNER, AGENT, AGENT],
        payment_ref="pay-ref-1",
        transfers_ownership=True,
    )


def test_expiry_and_default_return_custody_to_the_owner() -> None:
    opened_prior = [OWNER, AGENT]
    funded_prior = [OWNER, AGENT, AGENT]
    for from_status, prior, event in (
        ("escrow_opened", opened_prior, "market.escrow_expired"),
        ("escrow_funded", funded_prior, "market.escrow_expired"),
    ):
        expired = _move(
            from_status=from_status,
            to_status="escrow_expired",
            custody_subject_id=OWNER,
            prior_custody=list(prior),
            payment_ref="pay-ref-1" if from_status == "escrow_funded" else "",
        )
        assert expired["event"] == event
        assert expired["status"] == "escrow_expired"
        assert expired["owner_subject_id"] == OWNER
        assert expired["custody_subject_id"] == OWNER
        assert expired["custody_history"] == list(prior) + [OWNER]
        assert expired["holds_sol"] is False
        assert expired["funded"] is False
    for from_status, prior in (
        ("escrow_opened", opened_prior),
        ("escrow_funded", funded_prior),
    ):
        defaulted = _move(
            from_status=from_status,
            to_status="escrow_defaulted",
            custody_subject_id=OWNER,
            prior_custody=list(prior),
            payment_ref="",
        )
        assert defaulted["event"] == "market.escrow_defaulted"
        assert defaulted["status"] == "escrow_defaulted"
        assert defaulted["owner_subject_id"] == OWNER
        assert defaulted["custody_subject_id"] == OWNER
        assert defaulted["custody_history"][-1] == OWNER
        assert defaulted["holds_sol"] is False


def test_bad_transitions_ids_assets_and_times_are_refused() -> None:
    for origin, dest in (
        ("escrow_offered", "escrow_funded"),
        ("escrow_offered", "escrow_released"),
        ("escrow_opened", "escrow_released"),
        ("escrow_opened", "escrow_disputed"),
        ("escrow_funded", "escrow_opened"),
        ("escrow_released", "escrow_opened"),
        ("escrow_disputed", "escrow_released"),
        ("escrow_expired", "escrow_opened"),
        ("escrow_defaulted", "escrow_funded"),
        ("escrow_funded", "escrow_funded"),
    ):
        _refuses("bad_transition", from_status=origin, to_status=dest)
    _refuses("escrow_missing", escrow_id="")
    _refuses("sale_missing", sale_id="")
    _refuses("owner_missing", owner_subject_id="")
    _refuses("agent_missing", escrow_agent_subject_id="")
    _refuses("custody_missing", custody_subject_id="")
    _refuses("asset_missing", asset_refs=[])
    _refuses("asset_missing", asset_refs="chair")
    _refuses("asset_missing", asset_refs=[""])
    _refuses("repeated_asset", asset_refs=["chair", "chair"])
    _refuses("payment_ref", payment_ref=None)
    _refuses("bad_time", expires_at=1_000)
    _refuses("bad_time", opened_at=2_000, expires_at=1_000)
    _refuses("bad_time", opened_at=True, expires_at=2_000)
    _refuses("bad_time", opened_at=1_000, expires_at=False)
    _refuses("bad_custody", prior_custody=OWNER)
    _refuses("bad_custody", prior_custody=[""])
    _refuses("bad_custody", prior_custody=[OWNER, ""])
    _refuses("server_balance", writes_balance=True)
    _refuses("escrow_holds_sol", holds_sol=True)
    _refuses("escrow_holds_sol", sol_in_escrow=5)


def test_the_module_source_contains_no_sqlite() -> None:
    source = (NODE / "src" / "sprawl_trade_escrow.py").read_text(encoding="utf-8").lower()
    assert "sqlite" not in source
    assert "import solana" not in source
    assert "from solana" not in source
    assert "import sprawl_" not in source
    assert "from sprawl_" not in source
