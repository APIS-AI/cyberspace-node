from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_rental_count as rental_count
import sprawl_rental_lock as rental_lock
import sprawl_seen_rent as seen


RENTER = "T7XmrYDL3CAqjNjesM1SmM8bhPTPvWswFA8HfzFEgwS"
LANDLORD = "3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQj"
PRINCIPAL = 25_000
CONTRACT = "contract-1"
SIG_OPEN = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwS"
)
SIG_OTHER = (
    "4NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)
SIG_RELEASE = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwT"
)
END = "2099-01-01T00:00:00+00:00"


def _conn() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="seen-rent-")
    conn = sqlite3.connect(Path(directory) / "live.sqlite")
    conn.row_factory = sqlite3.Row
    return conn


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    ]


def _open(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "signature": SIG_OPEN,
        "kind": "rent_open",
        "contract_id": CONTRACT,
        "renter_wallet": RENTER,
        "landlord_wallet": LANDLORD,
        "principal": PRINCIPAL,
    }
    payload.update(overrides)
    return seen.remember(conn, **payload)


def _legacy(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE parcel_rentals (
            parcel_id TEXT PRIMARY KEY,
            room_ids_json TEXT NOT NULL,
            rental_end_at TEXT NOT NULL,
            rental_status TEXT NOT NULL,
            evicted_at TEXT,
            renter_identity_id TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute(
        """
        INSERT INTO parcel_rentals (
            parcel_id, room_ids_json, rental_end_at, rental_status, evicted_at, renter_identity_id
        ) VALUES ('parcel-1', '["room-1"]', ?, 'active', '', 'renter-1')
        """,
        (END,),
    )


def _publish(
    conn: sqlite3.Connection,
    *,
    contract_id: str | None = CONTRACT,
    principal: int | None = PRINCIPAL,
    renter_wallet: str | None = RENTER,
    landlord_wallet: str | None = LANDLORD,
) -> None:
    conn.execute(
        """
        CREATE TABLE parcel_rentals (
            parcel_id TEXT PRIMARY KEY,
            room_ids_json TEXT NOT NULL,
            rental_end_at TEXT NOT NULL,
            rental_status TEXT NOT NULL,
            evicted_at TEXT,
            renter_identity_id TEXT NOT NULL DEFAULT '',
            contract_id TEXT,
            principal INTEGER,
            renter_wallet TEXT,
            landlord_wallet TEXT
        )
        """
    )
    conn.execute(
        """
        INSERT INTO parcel_rentals (
            parcel_id, room_ids_json, rental_end_at, rental_status, evicted_at,
            renter_identity_id, contract_id, principal, renter_wallet, landlord_wallet
        ) VALUES ('parcel-1', '["room-1"]', ?, 'active', '', 'renter-1', ?, ?, ?, ?)
        """,
        (END, contract_id, principal, renter_wallet, landlord_wallet),
    )


def _row(conn: sqlite3.Connection) -> sqlite3.Row:
    columns = {str(item[1]) for item in conn.execute("PRAGMA table_info(parcel_rentals)")}
    count_sql = rental_count.sql_columns(columns)
    return conn.execute(
        f"""
        SELECT rental_end_at, rental_status, evicted_at, {count_sql}
        FROM parcel_rentals
        """
    ).fetchone()


def test_a_boolean_creates_no_rent_table() -> None:
    conn = _conn()
    try:
        seen.remember(
            conn,
            signature=True,
            kind="rent_open",
            contract_id=CONTRACT,
            renter_wallet=RENTER,
            landlord_wallet=LANDLORD,
            principal=PRINCIPAL,
        )
    except seen.SeenRentError as exc:
        assert exc.code == "boolean_not_sighting"
    else:
        raise AssertionError("boolean_not_sighting")
    assert _tables(conn) == []


def test_the_same_signature_returns_the_same_row() -> None:
    conn = _conn()
    first = _open(conn)
    second = _open(conn)
    assert first == second
    assert first["kind"] == "rent_open"
    assert first["signature"] == SIG_OPEN
    assert first["contract_id"] == CONTRACT
    assert first["renter_wallet"] == RENTER
    assert first["landlord_wallet"] == LANDLORD
    assert first["principal"] == PRINCIPAL
    assert first["writes_balance"] is False
    assert "balance" not in first
    assert conn.execute("SELECT COUNT(*) FROM seen_rent_signature").fetchone()[0] == 1
    columns = [info[1] for info in conn.execute("PRAGMA table_info(seen_rent_signature)")]
    for name in columns:
        for banned in ("lamport", "balance", "fee"):
            assert banned not in name


def test_a_different_field_does_not_rewrite_the_row() -> None:
    conn = _conn()
    _open(conn)
    try:
        _open(conn, principal=PRINCIPAL + 1)
    except seen.SeenRentError as exc:
        assert exc.code == "principal_mismatch"
    else:
        raise AssertionError("principal_mismatch")
    try:
        _open(conn, kind="rent_release")
    except seen.SeenRentError as exc:
        assert exc.code == "kind_mismatch"
    else:
        raise AssertionError("kind_mismatch")
    try:
        _open(conn, contract_id="contract-2")
    except seen.SeenRentError as exc:
        assert exc.code == "contract_mismatch"
    else:
        raise AssertionError("contract_mismatch")
    stored = seen.lookup(conn, SIG_OPEN)
    assert stored is not None
    assert stored["principal"] == PRINCIPAL
    assert stored["kind"] == "rent_open"
    assert stored["contract_id"] == CONTRACT
    assert conn.execute("SELECT COUNT(*) FROM seen_rent_signature").fetchone()[0] == 1


def test_a_publication_with_no_contract_counts_without_a_table() -> None:
    conn = _conn()
    _legacy(conn)
    row = _row(conn)
    accepted = rental_count.check_rental_count(conn, row)
    assert accepted["required"] is False
    assert accepted["counts"] is True
    assert accepted["contract_id"] == ""
    assert accepted["writes_balance"] is False
    assert accepted["holds_sol"] is False
    assert "balance" not in accepted
    assert rental_count.phase(conn, row) == "legacy"
    assert "seen_rent_signature" not in _tables(conn)
    locks = rental_lock.active_locks(conn)
    assert locks[0]["room_ids"] == {"room-1"}
    pending, active = rental_lock.tenants_to_return(conn, remembered=[])
    assert pending == []
    assert active[0]["renter_identity_id"] == "renter-1"
    assert active[0]["room_ids"] == ["room-1"]


def test_a_named_contract_without_an_open_does_not_count() -> None:
    conn = _conn()
    _publish(conn)
    row = _row(conn)
    try:
        rental_count.check_rental_count(conn, row)
    except rental_count.RentalCountError as exc:
        assert exc.code == "signature_not_seen"
    else:
        raise AssertionError("signature_not_seen")
    assert rental_count.phase(conn, row) == "waiting"
    assert rental_lock.active_locks(conn) == []
    pending, active = rental_lock.tenants_to_return(conn, remembered=[])
    assert pending == []
    assert active == []
    assert "seen_rent_signature" not in _tables(conn)


def test_one_matching_open_counts_and_drops_the_signature() -> None:
    conn = _conn()
    _publish(conn)
    _open(conn)
    row = _row(conn)
    accepted = rental_count.check_rental_count(conn, row)
    assert accepted["required"] is True
    assert accepted["counts"] is True
    assert accepted["contract_id"] == CONTRACT
    assert accepted["renter_wallet"] == RENTER
    assert accepted["landlord_wallet"] == LANDLORD
    assert accepted["principal"] == PRINCIPAL
    assert accepted["writes_balance"] is False
    assert accepted["holds_sol"] is False
    assert "signature" not in accepted
    assert "balance" not in accepted
    assert rental_count.phase(conn, row) == "open"
    assert rental_lock.active_locks(conn)[0]["parcel_id"] == "parcel-1"


def test_a_mismatch_or_a_second_open_does_not_count() -> None:
    conn = _conn()
    _publish(conn, principal=PRINCIPAL + 1)
    _open(conn)
    assert rental_count.phase(conn, _row(conn)) == "waiting"
    try:
        rental_count.check_rental_count(conn, _row(conn))
    except rental_count.RentalCountError as exc:
        assert exc.code == "principal_mismatch"
    else:
        raise AssertionError("principal_mismatch")
    _publish_wallet = _conn()
    _publish(_publish_wallet, renter_wallet=LANDLORD, landlord_wallet=RENTER)
    _open(_publish_wallet)
    try:
        rental_count.check_rental_count(_publish_wallet, _row(_publish_wallet))
    except rental_count.RentalCountError as exc:
        assert exc.code == "renter_mismatch"
    else:
        raise AssertionError("renter_mismatch")
    landlord = _conn()
    _publish(landlord)
    _open(
        landlord,
        landlord_wallet="3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQk",
        signature=SIG_OTHER,
    )
    try:
        rental_count.check_rental_count(landlord, _row(landlord))
    except rental_count.RentalCountError as exc:
        assert exc.code == "landlord_mismatch"
    else:
        raise AssertionError("landlord_mismatch")
    both = _conn()
    _publish(both)
    _open(both)
    _open(both, signature=SIG_OTHER)
    try:
        rental_count.check_rental_count(both, _row(both))
    except rental_count.RentalCountError as exc:
        assert exc.code == "rental_ambiguous"
    else:
        raise AssertionError("rental_ambiguous")
    assert rental_count.phase(both, _row(both)) == "waiting"
    assert rental_lock.active_locks(both) == []


def test_a_stored_release_stops_the_count() -> None:
    conn = _conn()
    _publish(conn)
    _open(conn)
    _open(conn, signature=SIG_RELEASE, kind="rent_release")
    try:
        rental_count.check_rental_count(conn, _row(conn))
    except rental_count.RentalCountError as exc:
        assert exc.code == "rental_released"
    else:
        raise AssertionError("rental_released")
    assert rental_count.phase(conn, _row(conn)) == "released"
    assert rental_lock.active_locks(conn) == []
    pending, active = rental_lock.tenants_to_return(conn, remembered=[])
    assert active == []
    assert pending == [
        {
            "parcel_id": "parcel-1",
            "renter_identity_id": "renter-1",
            "room_ids": ["room-1"],
        }
    ]


def test_a_balance_key_is_not_a_rental() -> None:
    conn = _conn()
    try:
        rental_count.check_rental_count(conn, {"contract_id": "", "balance": 1})
    except rental_count.RentalCountError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    assert "seen_rent_signature" not in _tables(conn)


def _runtime_helpers():
    path = Path(__file__).with_name("test_sprawl_node_runtime.py")
    spec = importlib.util.spec_from_file_location("runtime_rental_helpers", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_contract_rental_locks_only_after_the_stored_open(tmp_path: Path) -> None:
    helpers = _runtime_helpers()
    helpers._load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    runtime_mod = helpers._load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    runtime = runtime_mod.SprawlNodeRuntime.from_config(helpers._write_config(tmp_path))
    owner_id, _group_id = helpers._create_governed_group(runtime)
    room_id = helpers._create_room(runtime, 
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-contract-create"),
        title="Hall",
        min_x=40,
        min_y=0,
        min_z=0,
        max_x=50,
        max_y=10,
        max_z=3,
    )
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            CREATE TABLE parcel_rentals (
                parcel_id TEXT PRIMARY KEY,
                room_ids_json TEXT NOT NULL,
                rental_end_at TEXT NOT NULL,
                rental_status TEXT NOT NULL,
                evicted_at TEXT,
                renter_identity_id TEXT NOT NULL DEFAULT '',
                contract_id TEXT,
                principal INTEGER,
                renter_wallet TEXT,
                landlord_wallet TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO parcel_rentals (
                parcel_id, room_ids_json, rental_end_at, rental_status, evicted_at,
                renter_identity_id, contract_id, principal, renter_wallet, landlord_wallet
            ) VALUES ('parcel-1', ?, ?, 'active', '', ?, ?, ?, ?, ?)
            """,
            (json.dumps([room_id]), END, owner_id, CONTRACT, PRINCIPAL, RENTER, LANDLORD),
        )
        conn.commit()

    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-before-open"),
        title="Hall renamed",
        wall_thickness=0.4,
    )
    listed = {item["room_id"]: item for item in runtime.list_rooms()}
    assert "rental_status" not in listed[room_id]
    assert listed[room_id]["title"] == "Hall renamed"
    assert listed[room_id]["wall_thickness"] == 0.4

    with runtime._connect(runtime.paths.runtime_db) as conn:
        _open(conn)

    listed = {item["room_id"]: item for item in runtime.list_rooms()}
    assert listed[room_id]["rental_status"] == "active"
    assert listed[room_id]["parcel_id"] == "parcel-1"
    assert SIG_OPEN not in json.dumps(listed[room_id])
    with pytest.raises(runtime_mod.RoomStateError, match="rented_room_locked"):
        runtime.update_room(
            room_id=room_id,
            identity_id=owner_id,
            participant_id="owner-1",
            auth_proof=helpers._login(runtime, owner_id, "owner-while-open"),
            title="Changed",
            wall_thickness=1.5,
            boundary_settings={"north": {"wall_collision_mode": "non_colliding"}},
        )
    held = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert held["title"] == "Hall renamed"
    assert held["wall_thickness"] == 0.4
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        columns = [info[1] for info in conn.execute("PRAGMA table_info(parcel_rentals)")]
        for name in columns:
            assert "signature" not in name
            for banned in ("lamport", "balance", "fee"):
                assert banned not in name
        stored = conn.execute("SELECT contract_id, principal FROM parcel_rentals").fetchone()
        assert stored[0] == CONTRACT
        assert stored[1] == PRINCIPAL

    with runtime._connect(runtime.paths.runtime_db) as conn:
        _open(conn, signature=SIG_RELEASE, kind="rent_release")

    listed = {item["room_id"]: item for item in runtime.list_rooms()}
    assert "rental_status" not in listed[room_id]
    runtime.update_room(
        room_id=room_id,
        identity_id=owner_id,
        participant_id="owner-1",
        auth_proof=helpers._login(runtime, owner_id, "owner-after-release"),
        title="After",
        wall_thickness=0.5,
    )
    released = next(item for item in runtime.list_rooms() if item["room_id"] == room_id)
    assert released["title"] == "After"
    assert released["wall_thickness"] == 0.5
    assert "rental_status" not in released
