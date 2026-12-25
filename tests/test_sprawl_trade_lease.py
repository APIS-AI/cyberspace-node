from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_trade_lease as lease


OWNER = "owner-1"
LESSEE = "lessee-1"
LEASE = "lease-1"


def _start(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "lease_id": LEASE,
        "owner_subject_id": OWNER,
        "lessee_subject_id": LESSEE,
        "asset_refs": ["chair"],
        "lease_scope": "use",
        "status": "lease_open",
        "started_at": 1_000,
        "expires_at": 2_000,
        "recall_blocked": False,
        "possession_subject_id": LESSEE,
    }
    body.update(overrides)
    return lease.check_lease_start(**body)  # type: ignore[arg-type]


def _end(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "lease_id": LEASE,
        "owner_subject_id": OWNER,
        "lessee_subject_id": LESSEE,
        "from_status": "lease_open",
        "ended_at": 1_500,
        "expires_at": 2_000,
        "possession_subject_id": OWNER,
        "recall_blocked": True,
    }
    body.update(overrides)
    return lease.check_lease_end(**body)  # type: ignore[arg-type]


def _refuses_start(code: str, **overrides: object) -> None:
    try:
        _start(**overrides)
    except lease.TradeLeaseError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_end(code: str, **overrides: object) -> None:
    try:
        _end(**overrides)
    except lease.TradeLeaseError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_start_gives_possession_to_the_lessee_and_leaves_ownership() -> None:
    started = _start(asset_refs=["chair", "lamp"])
    assert started == {
        "kind": "lease_started",
        "lease_id": LEASE,
        "owner_subject_id": OWNER,
        "lessee_subject_id": LESSEE,
        "asset_refs": ("chair", "lamp"),
        "lease_scope": "use",
        "status": "lease_open",
        "started_at": 1_000,
        "expires_at": 2_000,
        "event": "market.lease_started",
        "recall_blocked": False,
        "blocking_lease_id": "",
        "possession_subject_id": LESSEE,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
        "parcel_rent": False,
    }
    assert started["owner_subject_id"] == OWNER
    assert started["possession_subject_id"] == LESSEE
    assert started["owner_subject_id"] != started["possession_subject_id"]


def test_a_recall_block_names_this_lease() -> None:
    started = _start(recall_blocked=True)
    assert started["recall_blocked"] is True
    assert started["blocking_lease_id"] == LEASE
    assert started["owner_subject_id"] == OWNER
    clear = _start(recall_blocked=False)
    assert clear["recall_blocked"] is False
    assert clear["blocking_lease_id"] == ""


def test_parcel_rent_is_refused() -> None:
    _refuses_start("parcel_rent", parcel_rent=True)
    _refuses_start("holds_sol", holds_sol=True)
    _refuses_start("server_balance", writes_balance=True)
    _refuses_start("ownership_stays", transfers_ownership=True)
    _refuses_start("same_party", lessee_subject_id=OWNER, possession_subject_id=OWNER)
    _refuses_start("asset_missing", asset_refs=[])
    _refuses_start("asset_missing", asset_refs=[""])
    _refuses_start("repeated_asset", asset_refs=["chair", "chair"])
    _refuses_start("scope_missing", lease_scope="")
    _refuses_start("status_not_open", status="lease_ended")
    _refuses_start("bad_time", expires_at=1_000)
    _refuses_start("bad_time", started_at=True)
    _refuses_start("possession_mismatch", possession_subject_id=OWNER)
    _refuses_start("lease_missing", lease_id="")
    _refuses_start("bad_recall", recall_blocked=1)


def test_end_returns_possession_and_does_not_transfer_ownership() -> None:
    ended = _end()
    assert ended == {
        "kind": "lease_ended",
        "lease_id": LEASE,
        "owner_subject_id": OWNER,
        "lessee_subject_id": LESSEE,
        "status": "lease_ended",
        "ended_at": 1_500,
        "expires_at": 2_000,
        "event": "market.lease_ended",
        "possession_subject_id": OWNER,
        "recall_blocked": False,
        "blocking_lease_id": "",
        "deleted": False,
        "holds_sol": False,
        "writes_balance": False,
        "transfers_ownership": False,
    }
    assert ended["owner_subject_id"] == OWNER
    assert ended["possession_subject_id"] == OWNER
    early = _end(ended_at=1_000, expires_at=2_000)
    assert early["ended_at"] == 1_000
    on_time = _end(ended_at=2_000, expires_at=2_000)
    assert on_time["status"] == "lease_ended"
    late = _end(ended_at=3_000, expires_at=2_000)
    assert late["possession_subject_id"] == OWNER
    _refuses_end("ownership_stays", transfers_ownership=True)
    _refuses_end("holds_sol", holds_sol=True)
    _refuses_end("server_balance", writes_balance=True)
    _refuses_end("not_open", from_status="lease_ended")
    _refuses_end("possession_mismatch", possession_subject_id=LESSEE)
    _refuses_end("bad_time", ended_at="soon")
    _refuses_end("same_party", lessee_subject_id=OWNER, possession_subject_id=OWNER)


def test_the_module_source_contains_no_sqlite() -> None:
    source = (NODE / "src" / "sprawl_trade_lease.py").read_text(encoding="utf-8").lower()
    assert "sqlite" not in source
    assert "import solana" not in source
    assert "from solana" not in source
    assert "import sprawl_" not in source
