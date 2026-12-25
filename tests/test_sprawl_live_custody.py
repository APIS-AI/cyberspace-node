from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_custody as custody  # noqa: E402
import sprawl_live_custody as live  # noqa: E402


OWNER = "owner-1"
CUSTODIAN = "custodian-1"
BENEFICIARY = "beneficiary-1"
ASSET = "asset-1"
COLUMNS = [
    "custody_id",
    "asset_ref",
    "owner_subject_id",
    "custodian_subject_id",
    "custodian_subject_type",
    "beneficiary_subject_id",
    "release_condition_type",
    "release_reason",
    "record_state",
    "accepted",
    "accepted_at",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-custody-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _payload(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "custody_id": "custody-1",
        "asset_ref": ASSET,
        "owner_subject_id": OWNER,
        "custodian_subject_id": CUSTODIAN,
        "custodian_subject_type": "service_principal",
        "beneficiary_subject_id": BENEFICIARY,
        "release_condition_type": "",
        "release_reason": "",
        "record_state": "offered",
        "accepted": False,
        "accepted_at": None,
    }
    body.update(overrides)
    return body


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_custody(conn, **_payload(**overrides))


def _row(conn: sqlite3.Connection, custody_id: str = "custody-1") -> tuple:
    found = conn.execute(
        """
        SELECT custody_id, asset_ref, owner_subject_id, custodian_subject_id,
               custodian_subject_type, beneficiary_subject_id,
               release_condition_type, release_reason, record_state, accepted,
               accepted_at
        FROM live_custody
        WHERE custody_id = ?
        """,
        (custody_id,),
    ).fetchone()
    assert found is not None
    return found


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _active(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "record_state": "active",
        "accepted": True,
        "accepted_at": 1_700_000_000,
        "release_condition_type": "settlement",
    }
    body.update(overrides)
    return body


def test_an_offer_stores_the_custodian_and_not_a_balance() -> None:
    conn = _private()
    offered = _store(conn)
    assert offered == {
        "kind": "custody_transition",
        "custody_id": "custody-1",
        "asset_ref": ASSET,
        "owner_subject_id": OWNER,
        "custodian_subject_id": CUSTODIAN,
        "custodian_subject_type": "service_principal",
        "beneficiary_subject_id": BENEFICIARY,
        "release_condition_type": "",
        "release_reason": "",
        "record_state": "offered",
        "accepted": False,
        "accepted_at": None,
        "event": "",
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
    assert offered["owner_subject_id"] != offered["custodian_subject_id"]
    assert _tables(conn) == ["live_custody"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_custody)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
    assert _row(conn) == (
        "custody-1",
        ASSET,
        OWNER,
        CUSTODIAN,
        "service_principal",
        BENEFICIARY,
        "",
        "",
        "offered",
        0,
        None,
    )


def test_a_refused_first_store_writes_nothing() -> None:
    conn = _private()
    try:
        _store(conn, holds_sol=True)
    except custody.CustodyError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("custodian_is_owner", {"custodian_subject_id": OWNER}),
        ("same_party", {"beneficiary_subject_id": CUSTODIAN}),
        ("two_custody", {"two_active": True}),
        ("owner_unchanged", {"owner_changed": True}),
        ("item_deleted", {"item_deleted": True}),
        ("bad_state", {"record_state": "pending"}),
        ("bad_subject_type", {"custodian_subject_type": "wallet"}),
        ("id_missing", {"custody_id": ""}),
        ("not_yet_active", {"accepted": True}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except custody.CustodyError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_custody").fetchone()[0] == 0


def test_accept_then_release_keeps_the_owner() -> None:
    conn = _private()
    _store(conn)
    accepted = _store(conn, **_active())
    assert accepted["event"] == "custody_accepted"
    assert accepted["record_state"] == "active"
    assert accepted["owner_subject_id"] == OWNER
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert accepted["item_deleted"] is False
    assert _row(conn)[8:] == ("active", 1, 1_700_000_000)
    released = _store(
        conn,
        record_state="released",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="bridge_unwrap",
        release_reason="bridge_unwrap",
    )
    assert released["event"] == "custody_released"
    assert released["owner_subject_id"] == OWNER
    assert released["item_deleted"] is False
    assert released["holds_sol"] is False
    assert _row(conn) == (
        "custody-1",
        ASSET,
        OWNER,
        CUSTODIAN,
        "service_principal",
        BENEFICIARY,
        "bridge_unwrap",
        "bridge_unwrap",
        "released",
        1,
        1_700_000_000,
    )


def test_expired_defaulted_and_disputed_stay_visible() -> None:
    conn = _private()
    _store(conn)
    expired = _store(conn, record_state="expired")
    assert expired["event"] == "custody_expired"
    assert expired["item_deleted"] is False
    assert _row(conn)[8:] == ("expired", 0, None)
    assert conn.execute("SELECT COUNT(*) FROM live_custody").fetchone()[0] == 1
    defaulted = _store(conn, custody_id="custody-2", record_state="defaulted")
    assert defaulted["event"] == "custody_defaulted"
    disputed = _store(
        conn,
        custody_id="custody-3",
        record_state="disputed",
        release_condition_type="dispute",
        release_reason="dispute",
    )
    assert disputed["event"] == "custody_disputed"
    assert disputed["owner_subject_id"] == OWNER
    assert _row(conn, "custody-3")[6:9] == ("dispute", "dispute", "disputed")
    assert conn.execute("SELECT COUNT(*) FROM live_custody").fetchone()[0] == 3


def test_one_asset_has_one_active_custody() -> None:
    conn = _private()
    _store(conn, **_active())
    _store(conn, custody_id="custody-2")
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(
            conn,
            custody_id="custody-2",
            holds_sol=True,
            **_active(accepted_at=1_700_000_100, release_condition_type="timeout"),
        )
    except custody.CustodyError as exc:
        assert exc.code == "two_custody"
    else:
        raise AssertionError("two_custody")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    try:
        _store(
            conn,
            custody_id="custody-3",
            holds_sol=True,
            **_active(accepted_at=1_700_000_100, release_condition_type="timeout"),
        )
    except custody.CustodyError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert conn.execute("SELECT COUNT(*) FROM live_custody").fetchone()[0] == 2
    try:
        _store(
            conn,
            custody_id="custody-3",
            **_active(accepted_at=1_700_000_100, release_condition_type="timeout"),
        )
    except custody.CustodyError as exc:
        assert exc.code == "two_custody"
    else:
        raise AssertionError("two_custody")
    other = _store(
        conn,
        custody_id="custody-4",
        asset_ref="asset-2",
        **_active(release_condition_type="timeout"),
    )
    assert other["event"] == "custody_accepted"
    assert other["asset_ref"] == "asset-2"
    _store(
        conn,
        record_state="released",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="settlement",
        release_reason="settlement",
    )
    activated = _store(
        conn,
        custody_id="custody-2",
        **_active(accepted_at=1_700_000_200, release_condition_type="timeout"),
    )
    assert activated["event"] == "custody_accepted"
    assert activated["owner_subject_id"] == OWNER
    assert _row(conn)[2] == OWNER
    assert _row(conn)[8] == "released"
    assert _row(conn, "custody-2")[8] == "active"
    assert _row(conn, "custody-4")[1] == "asset-2"
    assert _row(conn, "custody-4")[8] == "active"


def test_identity_mismatch_writes_nothing() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        {"asset_ref": "asset-9"},
        {"owner_subject_id": "owner-9"},
        {"custodian_subject_id": "custodian-9"},
        {"beneficiary_subject_id": "beneficiary-9"},
        {"custodian_subject_type": "local_actor"},
        {"asset_ref": "asset-9", "holds_sol": True},
        {"owner_subject_id": "owner-9", "record_state": "offered"},
    )
    for overrides in refused:
        try:
            _store(conn, **overrides)
        except custody.CustodyError as exc:
            assert exc.code == "custody_mismatch"
        else:
            raise AssertionError("custody_mismatch")
        assert _dump(conn) == before
        assert conn.total_changes == changes


def test_a_terminal_or_illegal_transition_writes_nothing() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, holds_sol=True)
    except custody.CustodyError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(
            conn,
            record_state="released",
            accepted=True,
            accepted_at=1_700_000_000,
            release_condition_type="settlement",
            release_reason="settlement",
        )
    except custody.CustodyError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _store(conn, **_active())
    try:
        _store(conn)
    except custody.CustodyError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _row(conn)[8] == "active"
    _store(
        conn,
        record_state="released",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="owner_recall",
        release_reason="owner_recall",
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(
            conn,
            asset_ref="asset-9",
            holds_sol=True,
            record_state="expired",
        )
    except custody.CustodyError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[8] == "released"
    assert conn.execute("SELECT COUNT(*) FROM live_custody").fetchone()[0] == 1


def test_a_first_released_observation_is_stored() -> None:
    conn = _private()
    released = _store(
        conn,
        record_state="released",
        accepted=True,
        accepted_at=1_700_000_000,
        release_condition_type="owner_recall",
        release_reason="owner_recall",
    )
    assert released["event"] == "custody_released"
    assert released["owner_subject_id"] == OWNER
    assert _row(conn)[8] == "released"
    assert _row(conn)[2] == OWNER
    try:
        _store(
            conn,
            record_state="expired",
        )
    except custody.CustodyError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _row(conn)[8] == "released"


def test_calls_are_keyword_only_and_the_module_does_not_call_solana() -> None:
    conn = _private()
    try:
        live.store_custody(conn, "custody-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("keyword-only")
    source = (NODE / "src" / "sprawl_live_custody.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "from solana" not in lowered
    assert "check_custody_transition" in source
    assert "from sprawl_custody import" in source
