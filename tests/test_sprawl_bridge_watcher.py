from __future__ import annotations

import base64
import importlib.util
import json
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / "src" / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                "[node]",
                'node_id = "11111111-1111-1111-1111-111111111111"',
                'display_name = "Watcher Test Node"',
                'description = "test"',
                'endpoint = "ws://127.0.0.1:9001"',
                'anonymity_policy = "allowed"',
                'public_access_mode = "direct"',
                'relay_mode = "none"',
                "headless = true",
                "",
                "[storage]",
                'sprawl_home = "./sprawl_home"',
                'registry_db = "registry/registry.sqlite"',
                'runtime_db = "runtime/runtime.sqlite"',
                'logs_dir = "logs"',
                'rooms_dir = "rooms"',
                "",
                "[keys]",
                'node_private_key = "keys/node.key"',
                'node_public_key = "keys/node.pub"',
                "",
                "[logging]",
                "archive_completed_rooms = true",
                "log_public_chat = true",
                "log_private_dm_bodies = false",
                "",
                "[capabilities]",
                "room_relay = true",
                "artifact_store = true",
                "",
                "[registry]",
                'mode = "local_only"',
                'canonical_registry_url = "http://127.0.0.1:9002"',
                'owner_identity_id = ""',
                "",
                "[rate_limit]",
                "per_minute = 120",
                "window_seconds = 60",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return config_path


def _login(runtime, identity_id: str, binding: str) -> str:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from sprawl_login_signature import challenge_signature

    issued = runtime.issue_login_challenge(
        identity_id=identity_id,
        session_binding=binding,
        session_binding_kind="test_session",
    )
    completed = runtime.complete_login(
        login_id=issued["login_id"],
        challenge_signed=challenge_signature(runtime, identity_id, issued["challenge"]),
    )
    return f"{completed['login_id']}:{completed['session_token']}:{uuid.uuid4()}"


def _modules():
    _load_module("sprawl_node_bootstrap", "sprawl_node_bootstrap.py")
    bridge_mod = _load_module("sprawl_bridge_solana", "sprawl_bridge_solana.py")
    runtime_mod = _load_module("sprawl_node_runtime", "sprawl_node_runtime.py")
    return bridge_mod, runtime_mod


def _enable(runtime, *, mint: str, deposit: str) -> None:
    object.__setattr__(runtime.config, "bridge_solana_enabled", True)
    object.__setattr__(runtime.config, "bridge_cluster", "devnet")
    object.__setattr__(runtime.config, "bridge_mint", mint)
    object.__setattr__(runtime.config, "bridge_deposit_address", deposit)
    object.__setattr__(runtime.config, "bridge_asset_code", "MESH")
    object.__setattr__(runtime.config, "bridge_commitment", "finalized")
    object.__setattr__(runtime.config, "bridge_mint_decimals", 9)
    object.__setattr__(runtime.config, "bridge_custodian_subject_id", "custodian-1")
    object.__setattr__(runtime.config, "bridge_poll_interval_seconds", 3600)


def _deposit_tx(deposit: str, mint: str, source: str, amount: str, memo: str | None, *, duplicate: bool = False):
    post = str(int(amount))
    transfer = {
        "program": "spl-token",
        "programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
        "parsed": {
            "type": "transferChecked",
            "info": {
                "source": source,
                "mint": mint,
                "destination": deposit,
                "tokenAmount": {"amount": amount, "decimals": 9},
            },
        },
    }
    instructions = [transfer]
    if memo is not None:
        instructions.append(
            {
                "program": "spl-memo",
                "programId": "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
                "parsed": memo,
            }
        )
    tx = {
        "meta": {
            "err": None,
            "preTokenBalances": [],
            "postTokenBalances": [
                {
                    "accountIndex": 2,
                    "mint": mint,
                    "uiTokenAmount": {"amount": post, "decimals": 9},
                }
            ],
        },
        "transaction": {
            "message": {
                "accountKeys": [
                    {"pubkey": source, "signer": True},
                    {"pubkey": source, "signer": False},
                    {"pubkey": deposit, "signer": False},
                    {"pubkey": mint, "signer": False},
                ],
                "instructions": instructions,
            }
        },
    }
    if duplicate:
        tx["meta"]["innerInstructions"] = [{"instructions": [transfer]}]
    return tx


class _FakeRpc:
    def __init__(self) -> None:
        self.phase = "arm"
        self.sends: list[str] = []
        self.statuses: dict[str, dict | None] = {}
        self.valid: dict[str, bool] = {}
        self.txs: dict[str, dict | None] = {}
        self.accounts: dict[str, dict] = {}
        self.newest = "sig-history"
        self.blockhash = ""
        self.pending_reads = 0
        self.ignore_tx: dict | None = None

    def newest_signature(self, address: str) -> str:
        return self.newest

    def signatures_until(self, address: str, until: str | None) -> list[str]:
        if self.phase == "arm":
            return []
        if not until:
            return ["sig-history"]
        if until == "sig-history":
            return ["sig-pending", "sig-new", "sig-unknown", "sig-wrong"]
        if until == "sig-new":
            return ["sig-pending"]
        return []

    def transaction(self, signature: str):
        if signature == "sig-pending":
            self.pending_reads += 1
            if self.pending_reads == 1:
                return None
            return self.ignore_tx
        return self.txs.get(signature)

    def token_account(self, address: str):
        return self.accounts.get(address)

    def latest_blockhash(self) -> str:
        return self.blockhash

    def signature_status(self, signature: str):
        return self.statuses.get(signature)

    def blockhash_valid(self, blockhash: str) -> bool:
        return self.valid.get(blockhash, True)

    def rent_exempt(self, space: int) -> int:
        return {82: 1_461_600, 165: 2_039_280}[space]

    def send(self, signed_tx: str) -> str:
        self.sends.append(signed_tx)
        return "submitted"


def test_bridge_codec_signs_one_transfer_and_hides_the_rpc_url():
    bridge_mod, _runtime_mod = _modules()
    assert bridge_mod.b58encode(b"\x00" * 32) == "1" * 32
    assert len(bridge_mod.b58decode(bridge_mod.TOKEN_PROGRAM)) == 32
    assert bridge_mod.b58encode(bridge_mod.b58decode(bridge_mod.TOKEN_PROGRAM)) == bridge_mod.TOKEN_PROGRAM
    assert len(bridge_mod.b58decode(bridge_mod.MEMO_PROGRAM)) == 32
    assert bridge_mod.rpc_url_ok("http://user:pass@127.0.0.1/rpc") is False
    assert bridge_mod.rpc_url_ok("file:///tmp/rpc") is False
    assert bridge_mod.rpc_url_ok("http://127.0.0.1/rpc") is True
    assert bridge_mod.rpc_url_ok("http://localhost/rpc") is True
    assert bridge_mod.rpc_url_ok("http://[::1]/rpc") is True
    assert bridge_mod.rpc_url_ok("https://example.com/rpc") is True
    assert bridge_mod.rpc_url_ok("http://example.com/rpc") is False

    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    same = bridge_mod.load_signer(json.dumps(list(bytes(range(32)))))
    assert same.public_key == signer.public_key
    with pytest.raises(ValueError):
        bridge_mod.load_signer(bridge_mod.b58encode(bytes(range(32)) + (b"\x00" * 32)))

    mint = bridge_mod.b58encode(bytes([3]) * 32)
    source = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    signature, encoded = bridge_mod.signed_transfer_checked(
        signer=signer,
        source=source,
        destination=destination,
        mint=mint,
        amount_units=1_000_000_000,
        decimals=9,
        blockhash=blockhash,
    )
    raw = base64.b64decode(encoded)
    assert raw[0] == 1
    assert bridge_mod.b58encode(raw[1:65]) == signature
    message = raw[65:]
    Ed25519PublicKey.from_public_bytes(signer.public_bytes).verify(raw[1:65], message)
    assert message[0:3] == bytes([1, 0, 2])
    assert message[4:36] == signer.public_bytes
    assert (1_000_000_000).to_bytes(8, "little") in message
    assert bridge_mod.format_token_amount(1, 9) == "0.000000001"

    rpc = bridge_mod.SolanaRpc("http://127.0.0.1:9/secret-path", commitment="finalized", timeout=1)
    assert repr(rpc) == "SolanaRpc()"
    with pytest.raises(bridge_mod.BridgeRpcError) as raised:
        rpc.newest_signature("1" * 32)
    assert str(raised.value) == "bridge_rpc_unavailable"
    assert "secret-path" not in str(raised.value)
    assert raised.value.__cause__ is None


def test_rpc_refuses_a_wrong_id_and_a_body_over_the_cap(monkeypatch):
    bridge_mod, _runtime_mod = _modules()

    class _Response:
        def __init__(self, payload: bytes) -> None:
            self._payload = payload

        def read(self, n: int = -1) -> bytes:
            if n is None or n < 0:
                return self._payload
            return self._payload[:n]

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> bool:
            return False

    bodies = iter(
        [
            json.dumps({"jsonrpc": "2.0", "id": 2, "result": []}).encode(),
            b"x" * (bridge_mod.RPC_RESPONSE_LIMIT + 1),
        ]
    )

    def _open(_request, timeout=0):
        return _Response(next(bodies))

    monkeypatch.setattr(bridge_mod.urllib.request, "urlopen", _open)
    rpc = bridge_mod.SolanaRpc("http://127.0.0.1:9/rpc", commitment="finalized", timeout=1)
    with pytest.raises(bridge_mod.BridgeRpcError, match="bridge_rpc_unavailable"):
        rpc.newest_signature("1" * 32)
    with pytest.raises(bridge_mod.BridgeRpcError, match="bridge_rpc_unavailable"):
        rpc.newest_signature("1" * 32)


def test_classify_deposit_credits_one_inbound_transfer():
    bridge_mod, _runtime_mod = _modules()
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    source = bridge_mod.b58encode(bytes([8]) * 32)
    other = bridge_mod.b58encode(bytes([9]) * 32)
    good = _deposit_tx(deposit, mint, source, "2000000000", "subject-1", duplicate=True)
    credited = bridge_mod.classify_deposit(good, deposit_address=deposit, mint=mint, decimals=9)
    assert credited.kind == "credit"
    assert credited.amount == "2"
    assert credited.subject_id == "subject-1"
    assert credited.source == source

    missing = _deposit_tx(deposit, mint, source, "1", None)
    assert bridge_mod.classify_deposit(missing, deposit_address=deposit, mint=mint, decimals=9).reason == "missing_subject"
    wrong = _deposit_tx(deposit, other, source, "1", "subject-1")
    assert bridge_mod.classify_deposit(wrong, deposit_address=deposit, mint=mint, decimals=9).reason == "mint_mismatch"
    failed = _deposit_tx(deposit, mint, source, "1", "subject-1")
    failed["meta"]["err"] = {"InstructionError": [0, "Custom"]}
    assert bridge_mod.classify_deposit(failed, deposit_address=deposit, mint=mint, decimals=9).kind == "ignore"
    outbound = _deposit_tx(other, mint, deposit, "1", "subject-1")
    assert bridge_mod.classify_deposit(outbound, deposit_address=deposit, mint=mint, decimals=9).kind == "ignore"
    mismatch = _deposit_tx(deposit, mint, source, "5", "subject-1")
    mismatch["meta"]["postTokenBalances"][0]["uiTokenAmount"]["amount"] = "4"
    assert bridge_mod.classify_deposit(mismatch, deposit_address=deposit, mint=mint, decimals=9).reason == "amount_conflict"
    second = _deposit_tx(deposit, mint, source, "5", "subject-1")
    second["transaction"]["message"]["instructions"].append(
        _deposit_tx(deposit, mint, other, "6", None)["transaction"]["message"]["instructions"][0]
    )
    second["meta"]["postTokenBalances"][0]["uiTokenAmount"]["amount"] = "11"
    assert bridge_mod.classify_deposit(second, deposit_address=deposit, mint=mint, decimals=9).reason == "ambiguous_transfer"


def _withdrawal_tx(source: str, destination: str, mint: str, amount: str, *, decimals: int = 9):
    units = int(amount)
    return {
        "meta": {
            "err": None,
            "preTokenBalances": [
                {"accountIndex": 1, "mint": mint, "uiTokenAmount": {"amount": "5000000000", "decimals": decimals}},
                {"accountIndex": 2, "mint": mint, "uiTokenAmount": {"amount": "0", "decimals": decimals}},
            ],
            "postTokenBalances": [
                {
                    "accountIndex": 1,
                    "mint": mint,
                    "uiTokenAmount": {"amount": str(5_000_000_000 - units), "decimals": decimals},
                },
                {"accountIndex": 2, "mint": mint, "uiTokenAmount": {"amount": amount, "decimals": decimals}},
            ],
        },
        "transaction": {
            "message": {
                "accountKeys": [
                    {"pubkey": "signer", "signer": True},
                    {"pubkey": source, "signer": False},
                    {"pubkey": destination, "signer": False},
                    {"pubkey": mint, "signer": False},
                ],
                "instructions": [
                    {
                        "program": "spl-token",
                        "programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                        "parsed": {
                            "type": "transferChecked",
                            "info": {
                                "source": source,
                                "mint": mint,
                                "destination": destination,
                                "tokenAmount": {"amount": amount, "decimals": decimals},
                            },
                        },
                    }
                ],
            }
        },
    }


def test_landed_withdrawal_requires_the_exact_outbound_transfer():
    bridge_mod, _runtime_mod = _modules()
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    source = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    other = bridge_mod.b58encode(bytes([8]) * 32)
    good = _withdrawal_tx(source, destination, mint, "1000000000")
    assert bridge_mod.landed_withdrawal(
        good,
        source=source,
        destination=destination,
        mint=mint,
        amount_units=1_000_000_000,
        decimals=9,
    ) is True
    assert (
        bridge_mod.landed_withdrawal(
            None,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is None
    )
    assert (
        bridge_mod.landed_withdrawal(
            good,
            source=source,
            destination=other,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is False
    )
    short = _withdrawal_tx(source, destination, mint, "1000000000")
    short["meta"]["postTokenBalances"][0]["uiTokenAmount"]["amount"] = "4999999999"
    assert (
        bridge_mod.landed_withdrawal(
            short,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is False
    )
    failed = _withdrawal_tx(source, destination, mint, "1000000000")
    failed["meta"]["err"] = {"InstructionError": [0, "Custom"]}
    assert (
        bridge_mod.landed_withdrawal(
            failed,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is False
    )
    created = _withdrawal_tx(source, destination, mint, "1000000000")
    created["meta"]["preTokenBalances"] = [
        item for item in created["meta"]["preTokenBalances"] if item["accountIndex"] != 2
    ]
    assert (
        bridge_mod.landed_withdrawal(
            created,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is True
    )
    missing_source = _withdrawal_tx(source, destination, mint, "1000000000")
    missing_source["meta"]["preTokenBalances"] = [
        item for item in missing_source["meta"]["preTokenBalances"] if item["accountIndex"] != 1
    ]
    assert (
        bridge_mod.landed_withdrawal(
            missing_source,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is None
    )
    overshot = _withdrawal_tx(source, destination, mint, "1000000000")
    overshot["meta"]["preTokenBalances"] = [
        item for item in overshot["meta"]["preTokenBalances"] if item["accountIndex"] != 2
    ]
    overshot["meta"]["postTokenBalances"][1]["uiTokenAmount"]["amount"] = "1000000001"
    assert (
        bridge_mod.landed_withdrawal(
            overshot,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is False
    )
    incomplete = {"transaction": {"message": {"accountKeys": []}}}
    assert (
        bridge_mod.landed_withdrawal(
            incomplete,
            source=source,
            destination=destination,
            mint=mint,
            amount_units=1_000_000_000,
            decimals=9,
        )
        is None
    )


def test_three_landing_mismatches_fail_the_withdrawal_and_a_missing_body_does_not(tmp_path, monkeypatch):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    source = bridge_mod.b58encode(bytes([8]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Mismatch")

    fake = _FakeRpc()
    fake.blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    fake.accounts[deposit] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 5_000_000_000,
        "decimals": 9,
    }
    fake.accounts[destination] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": bridge_mod.b58encode(bytes([7]) * 32),
        "amount": 0,
        "decimals": 9,
    }
    fake.txs["sig-new"] = _deposit_tx(deposit, mint, source, "2000000000", alice_id)
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    fake.phase = "live"
    fake.signatures_until = lambda _address, until: ["sig-new"] if until == "sig-history" else []
    fake.statuses["sig-new"] = {"err": None, "confirmationStatus": "finalized"}
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0] == "2"

    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-mismatch",
        auth_proof=_login(runtime, alice_id, "alice-mismatch-w1"),
        amount="1",
        destination_ref=destination,
        client_request_id="mismatch-1",
    )
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    stored = runtime._require_bridge_withdrawal(withdrawal_id)
    assert stored["status"] == "withdrawal_sent"
    signature = str(stored["external_tx_ref"])
    fake.statuses[signature] = {"err": None, "confirmationStatus": "finalized"}

    def mismatch_count() -> int:
        with sqlite3.connect(runtime.paths.runtime_db) as conn:
            raw = conn.execute(
                "SELECT metadata_json FROM bridge_withdrawals WHERE withdrawal_id = ?",
                (withdrawal_id,),
            ).fetchone()[0]
        return int(json.loads(raw or "{}").get("landing_mismatch_count") or 0)

    for _ in range(2):
        assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
        assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_sent"
    assert mismatch_count() == 0

    fake.txs[signature] = _withdrawal_tx(deposit, destination, mint, "2000000000")
    for expected in (1, 2):
        assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
        assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_sent"
        assert mismatch_count() == expected
    page = runtime.page_bridge_withdrawals(alice_id)["items"][0]
    assert "signed_tx" not in page
    assert "landing_mismatch_count" not in page
    assert "landing_mismatch_count" not in page["metadata"]

    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_failed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        released = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_released'",
            (withdrawal_id,),
        ).fetchone()[0]
        consumed = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_consumed'",
            (withdrawal_id,),
        ).fetchone()[0]
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
    assert released == 1
    assert consumed == 0
    assert balance == "2"
    failed_page = runtime.page_bridge_withdrawals(alice_id)["items"][0]
    assert "landing_mismatch_count" not in failed_page["metadata"]


def test_watcher_stays_off_until_preflight_passes(tmp_path, monkeypatch):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    fake = _FakeRpc()
    assert runtime.run_bridge_watcher_once(fake) == {"ok": False, "detail": "bridge_disabled"}
    assert runtime.start_bridge_watcher() is False
    assert runtime.bridge_health_fields() is None
    assert fake.sends == []

    _enable(runtime, mint="MeshMintPlaceholderValue", deposit="MeshDepositPlaceholderValue")
    assert runtime.run_bridge_watcher_once(fake)["detail"] == "bridge_not_configured"
    health = runtime.bridge_health_fields()
    assert health["bridge_enabled"] is True
    assert health["bridge_preflight"] == "bridge_not_configured"
    assert health["bridge_watcher_last_ok_at"] is None
    assert fake.sends == []

    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    _enable(runtime, mint=mint, deposit=deposit)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    ready = runtime.bridge_health_fields()
    rendered = json.dumps(ready)
    assert ready["bridge_preflight"] == "ok"
    assert secret not in rendered
    assert "test-token" not in rendered
    mismatch = runtime.run_bridge_watcher_once(_FakeRpc())
    assert mismatch == {"ok": False, "detail": "bridge_custody_mismatch"}
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_watcher_checkpoint").fetchone()[0] == 0
    assert runtime.start_bridge_watcher() is True
    assert runtime.stop_bridge_watcher(timeout=2) is True


def test_watcher_arms_then_credits_once_and_broadcasts_only_the_stored_signature(tmp_path, monkeypatch):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    source = bridge_mod.b58encode(bytes([8]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    assert signer.public_key not in {mint, deposit, destination, source}
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Watch")

    fake = _FakeRpc()
    fake.blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    fake.accounts[deposit] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 5_000_000_000,
        "decimals": 9,
    }
    fake.accounts[destination] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": bridge_mod.b58encode(bytes([7]) * 32),
        "amount": 0,
        "decimals": 9,
    }
    fake.txs["sig-history"] = _deposit_tx(deposit, mint, source, "9000000000", alice_id)
    fake.txs["sig-new"] = _deposit_tx(deposit, mint, source, "2000000000", alice_id, duplicate=True)
    fake.txs["sig-wrong"] = _deposit_tx(deposit, mint, source, "1", None)
    fake.txs["sig-unknown"] = _deposit_tx(deposit, mint, source, "1", "not-a-person")
    fake.ignore_tx = {
        "meta": {"err": None, "preTokenBalances": [], "postTokenBalances": []},
        "transaction": {"message": {"accountKeys": [{"pubkey": deposit}], "instructions": []}},
    }

    armed = runtime.run_bridge_watcher_once(fake)
    assert armed == {"ok": True}
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        checkpoint = conn.execute(
            "SELECT last_signature, last_ok_at FROM bridge_watcher_checkpoint"
        ).fetchone()
        assert conn.execute("SELECT COUNT(*) FROM bridge_deposits").fetchone()[0] == 0
    assert checkpoint[0] == "sig-history"
    assert checkpoint[1]

    for sig in ("sig-wrong", "sig-unknown", "sig-new", "sig-pending"):
        fake.statuses[sig] = {"err": None, "confirmationStatus": "finalized"}
    fake.phase = "live"
    credited = runtime.run_bridge_watcher_once(fake)
    assert credited == {"ok": True}
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        rows = conn.execute(
            "SELECT external_tx_ref, status, amount FROM bridge_deposits ORDER BY external_tx_ref"
        ).fetchall()
        held = checkpoint_sig = conn.execute(
            "SELECT last_signature FROM bridge_watcher_checkpoint"
        ).fetchone()[0]
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
        accounts = conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0]
    assert held == "sig-new"
    assert accounts == 1
    assert balance == "2"
    assert ("sig-history",) not in {(row[0],) for row in rows}
    by_sig = {row[0]: row for row in rows}
    assert by_sig["sig-new"][1] == "deposit_credited"
    assert by_sig["sig-wrong"][1] == "deposit_rejected"
    assert json.loads(conn_metadata(runtime, "sig-wrong"))["reason"] == "missing_subject"
    assert json.loads(conn_metadata(runtime, "sig-unknown"))["reason"] == "unknown_subject"
    assert "sig-pending" not in by_sig

    released = runtime.run_bridge_watcher_once(fake)
    assert released == {"ok": True}
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT last_signature FROM bridge_watcher_checkpoint").fetchone()[0] == "sig-pending"
        assert conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0] == "2"
        assert conn.execute(
            "SELECT COUNT(*) FROM bridge_deposits WHERE external_tx_ref = 'sig-new' AND status = 'deposit_credited'"
        ).fetchone()[0] == 1

    first_id = runtime.request_bridge_withdrawal(
        participant_id="alice-watch",
        auth_proof=_login(runtime, alice_id, "alice-watch-w1"),
        amount="1",
        destination_ref=destination,
        client_request_id="watch-1",
    )
    sent = runtime.run_bridge_watcher_once(fake)
    assert sent == {"ok": True}
    assert len(fake.sends) == 1
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        stored = conn.execute(
            "SELECT status, external_tx_ref, signed_tx, recent_blockhash FROM bridge_withdrawals WHERE withdrawal_id = ?",
            (first_id,),
        ).fetchone()
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
    assert stored[0] == "withdrawal_sent"
    assert stored[2]
    assert balance == "1"
    assert "signed_tx" not in runtime.page_bridge_withdrawals(alice_id)["items"][0]
    raw = base64.b64decode(fake.sends[0])
    assert bridge_mod.b58encode(raw[1:65]) == stored[1]

    resent = runtime.run_bridge_watcher_once(fake)
    assert resent == {"ok": True}
    assert fake.sends == [fake.sends[0], fake.sends[0]]
    fake.statuses[stored[1]] = {"err": None, "confirmationStatus": "confirmed"}
    waiting = runtime.run_bridge_watcher_once(fake)
    assert waiting == {"ok": True}
    assert runtime._require_bridge_withdrawal(first_id)["status"] == "withdrawal_sent"
    fake.statuses[stored[1]] = {"err": None, "confirmationStatus": "finalized"}
    unmatched = runtime.run_bridge_watcher_once(fake)
    assert unmatched == {"ok": True}
    assert runtime._require_bridge_withdrawal(first_id)["status"] == "withdrawal_sent"
    fake.txs[stored[1]] = _withdrawal_tx(deposit, destination, mint, "2000000000")
    wrong_amount = runtime.run_bridge_watcher_once(fake)
    assert wrong_amount == {"ok": True}
    assert runtime._require_bridge_withdrawal(first_id)["status"] == "withdrawal_sent"
    fake.txs[stored[1]] = _withdrawal_tx(deposit, destination, mint, "1000000000")
    final = runtime.run_bridge_watcher_once(fake)
    assert final == {"ok": True}
    assert runtime._require_bridge_withdrawal(first_id)["status"] == "withdrawal_completed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        consumed = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_consumed'",
            (first_id,),
        ).fetchone()[0]
        released_hold = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_released'",
            (first_id,),
        ).fetchone()[0]
    assert consumed == 1
    assert released_hold == 0
    assert len(fake.sends) == 2

    second_hash = bridge_mod.b58encode(bytes([7]) * 32)
    fake.blockhash = second_hash
    second_id = runtime.request_bridge_withdrawal(
        participant_id="alice-watch",
        auth_proof=_login(runtime, alice_id, "alice-watch-w2"),
        amount="1",
        destination_ref=destination,
        client_request_id="watch-2",
    )
    runtime.run_bridge_watcher_once(fake)
    assert len(fake.sends) == 3
    fake.valid[second_hash] = False
    expired = runtime.run_bridge_watcher_once(fake)
    assert expired == {"ok": True}
    assert len(fake.sends) == 3
    assert runtime._require_bridge_withdrawal(second_id)["status"] == "withdrawal_failed"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
        released_second = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_released'",
            (second_id,),
        ).fetchone()[0]
    assert balance == "1"
    assert released_second == 1
    runtime.run_bridge_watcher_once(fake)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_released'",
            (second_id,),
        ).fetchone()[0] == 1


def conn_metadata(runtime, signature: str) -> str:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        return conn.execute(
            "SELECT metadata_json FROM bridge_deposits WHERE external_tx_ref = ?",
            (signature,),
        ).fetchone()[0]


def test_watcher_holds_a_deposit_until_the_commitment(tmp_path, monkeypatch, caplog):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    source = bridge_mod.b58encode(bytes([8]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Gate")
    deposit_tx = _deposit_tx(deposit, mint, source, "2000000000", alice_id)

    class _GateRpc:
        def __init__(self) -> None:
            self.reads: list[str] = []
            self.sends: list[str] = []
            self.phase = "arm"
            self.statuses = {
                "dep-fail": {
                    "err": {"InstructionError": [0, "Custom"]},
                    "confirmationStatus": "finalized",
                },
                "dep-ok": {"err": None, "confirmationStatus": "confirmed"},
            }

        def newest_signature(self, address: str) -> str:
            return "dep-base"

        def signatures_until(self, address: str, until: str | None) -> list[str]:
            if self.phase == "arm":
                return []
            if until == "dep-base":
                return ["dep-ok", "dep-fail"]
            if until == "dep-fail":
                return ["dep-ok"]
            return []

        def signature_status(self, signature: str):
            return self.statuses.get(signature)

        def transaction(self, signature: str):
            self.reads.append(signature)
            if signature == "dep-ok":
                return deposit_tx
            return None

        def token_account(self, address: str):
            if address != deposit:
                return None
            return {
                "program_id": bridge_mod.TOKEN_PROGRAM,
                "mint": mint,
                "authority": signer.public_key,
                "amount": 2_000_000_000,
                "decimals": 9,
            }

        def latest_blockhash(self) -> str:
            return ""

        def blockhash_valid(self, blockhash: str) -> bool:
            return True

        def rent_exempt(self, space: int) -> int:
            return {82: 1, 165: 1}[space]

        def send(self, signed_tx: str) -> str:
            self.sends.append(signed_tx)
            return "submitted"

    fake = _GateRpc()
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    fake.phase = "live"
    caplog.set_level("WARNING")
    held = runtime.run_bridge_watcher_once(fake)
    assert held == {"ok": True}
    assert fake.reads == []
    assert fake.sends == []
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT last_signature FROM bridge_watcher_checkpoint").fetchone()[0] == "dep-fail"
        assert conn.execute("SELECT COUNT(*) FROM bridge_deposits").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM commerce_accounts").fetchone()[0] == 0
    assert caplog.text.count("bridge_deposit_chain_rejected") == 1

    still_held = runtime.run_bridge_watcher_once(fake)
    assert still_held == {"ok": True}
    assert fake.reads == []
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bridge_deposits").fetchone()[0] == 0
        assert conn.execute("SELECT last_signature FROM bridge_watcher_checkpoint").fetchone()[0] == "dep-fail"
    assert caplog.text.count("bridge_deposit_chain_rejected") == 1

    fake.statuses["dep-ok"] = {"err": None, "confirmationStatus": "finalized"}
    credited = runtime.run_bridge_watcher_once(fake)
    assert credited == {"ok": True}
    assert fake.reads == ["dep-ok"]
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            "SELECT status, amount FROM bridge_deposits WHERE external_tx_ref = 'dep-ok'"
        ).fetchone()
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
        checkpoint = conn.execute("SELECT last_signature FROM bridge_watcher_checkpoint").fetchone()[0]
    assert row == ("deposit_credited", "2")
    assert balance == "2"
    assert checkpoint == "dep-ok"
    assert _event_count(runtime, "bridge.deposit_credited") == 1

    again = runtime.run_bridge_watcher_once(fake)
    assert again == {"ok": True}
    assert fake.reads == ["dep-ok"]
    assert _event_count(runtime, "bridge.deposit_credited") == 1
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0] == "2"
        assert conn.execute("SELECT COUNT(*) FROM bridge_deposits").fetchone()[0] == 1


def test_watcher_does_not_broadcast_when_custody_cannot_cover(tmp_path, monkeypatch, caplog):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Empty")
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-small",
        amount="1",
        subject_id=alice_id,
    )
    runtime.credit_bridge_deposit(deposit_id)
    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-empty",
        auth_proof=_login(runtime, alice_id, "alice-empty-w"),
        amount="1",
        destination_ref=destination,
        client_request_id="empty-1",
    )
    fake = _FakeRpc()
    fake.phase = "arm"
    fake.newest = "sig-history"
    fake.blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    fake.accounts[deposit] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 0,
        "decimals": 9,
    }
    fake.accounts[destination] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 0,
        "decimals": 9,
    }
    result = runtime.run_bridge_watcher_once(fake)
    assert result == {"ok": True}
    assert fake.sends == []
    assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_approved"
    assert runtime._require_bridge_withdrawal(withdrawal_id)["external_tx_ref"] is None
    assert "bridge_insolvent" in caplog.text


def _tx_message(encoded: str) -> tuple[bytes, bytes]:
    raw = base64.b64decode(encoded)
    count = raw[0]
    assert count < 128
    message = raw[1 + 64 * count :]
    return raw, message


def _seed_item(runtime, owner_id: str, item_id: str) -> None:
    now = "2026-10-02T16:00:00+00:00"
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        conn.execute(
            """
            INSERT INTO asset_ownership_records (
                ownership_id, asset_class, asset_id, owner_subject_id, owner_subject_type,
                status, acquired_via_event_id, acquired_at, ended_at,
                transfer_restrictions_json, metadata_json
            ) VALUES (?, 'item_instance', ?, ?, 'canonical_identity', 'active', NULL, ?, NULL, '{}', '{}')
            """,
            (str(uuid.uuid4()), item_id, owner_id, now),
        )
        conn.execute(
            """
            INSERT INTO asset_possession_records (
                possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                location_type, location_ref, status, effective_from, effective_until, metadata_json
            ) VALUES (?, 'item_instance', ?, ?, 'canonical_identity', 'owner_inventory', ?, 'present', ?, NULL, '{}')
            """,
            (str(uuid.uuid4()), item_id, owner_id, owner_id, now),
        )


def _possession(runtime, item_id: str) -> tuple[str, str] | None:
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        row = conn.execute(
            """
            SELECT possessor_subject_type, location_type
            FROM asset_possession_records
            WHERE asset_class = 'item_instance' AND asset_id = ? AND effective_until IS NULL
            """,
            (item_id,),
        ).fetchone()
    if row is None:
        return None
    return row[0], row[1]


def _event_count(runtime, kind: str, record_id: str | None = None) -> int:
    sql = "SELECT COUNT(*) FROM bridge_events WHERE event_kind = ?"
    params: list[str] = [kind]
    if record_id is not None:
        sql += " AND record_id = ?"
        params.append(record_id)
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        return conn.execute(sql, tuple(params)).fetchone()[0]


def test_item_mint_and_burn_sign_supply_one_and_hide_the_rpc_url(monkeypatch):
    bridge_mod, _runtime_mod = _modules()
    assert len(bridge_mod.b58decode(bridge_mod.SYSTEM_PROGRAM)) == 32
    assert len(bridge_mod.b58decode(bridge_mod.RENT_SYSVAR)) == 32
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    signature, encoded, mint, token = bridge_mod.signed_item_mint(
        signer=signer,
        blockhash=blockhash,
        mint_rent=1_461_600,
        account_rent=2_039_280,
    )
    raw, message = _tx_message(encoded)
    assert raw[0] == 3
    assert message[0:3] == bytes([3, 0, 3])
    assert bridge_mod.b58encode(raw[1:65]) == signature
    for index in range(3):
        sig = raw[1 + 64 * index : 1 + 64 * (index + 1)]
        pub = message[4 + 32 * index : 4 + 32 * (index + 1)]
        Ed25519PublicKey.from_public_bytes(pub).verify(sig, message)
    assert bridge_mod.b58encode(message[36:68]) == mint
    assert bridge_mod.b58encode(message[68:100]) == token
    assert (1_461_600).to_bytes(8, "little") in message
    assert (2_039_280).to_bytes(8, "little") in message
    assert bytes([7]) + (1).to_bytes(8, "little") in message

    burn_sig, burn_tx = bridge_mod.signed_item_burn(
        signer=signer,
        mint=mint,
        token_account=token,
        blockhash=blockhash,
    )
    burn_raw, burn_message = _tx_message(burn_tx)
    assert burn_raw[0] == 1
    assert bridge_mod.b58encode(burn_raw[1:65]) == burn_sig
    Ed25519PublicKey.from_public_bytes(signer.public_bytes).verify(burn_raw[1:65], burn_message)
    assert bytes([8]) + (1).to_bytes(8, "little") in burn_message

    class _Response:
        def __init__(self, payload: dict) -> None:
            self._payload = payload

        def read(self, n: int = -1) -> bytes:
            raw = json.dumps(self._payload).encode()
            if n is None or n < 0:
                return raw
            return raw[:n]

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> bool:
            return False

    def _open(request, timeout=0):
        assert "secret-path" in request.full_url
        body = json.loads(request.data.decode())
        if body["method"] == "getMinimumBalanceForRentExemption":
            return _Response({"jsonrpc": "2.0", "id": 1, "result": 1_461_600})
        return _Response(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "context": {"slot": 1},
                    "value": {
                        "owner": bridge_mod.TOKEN_PROGRAM,
                        "data": {
                            "parsed": {
                                "info": {
                                    "mint": mint,
                                    "owner": signer.public_key,
                                    "tokenAmount": {"amount": "1", "decimals": 0},
                                }
                            }
                        },
                    },
                },
            }
        )

    monkeypatch.setattr(bridge_mod.urllib.request, "urlopen", _open)
    rpc = bridge_mod.SolanaRpc("http://127.0.0.1:9/secret-path", commitment="finalized", timeout=1)
    assert rpc.rent_exempt(82) == 1_461_600
    account = rpc.token_account(token)
    assert account == {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 1,
        "decimals": 0,
    }
    assert "secret-path" not in repr(rpc)


def test_watcher_mints_and_burns_one_item_and_skips_a_hand_completed_wrap(tmp_path, monkeypatch):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Item")
    _seed_item(runtime, alice_id, "item-mint")
    _seed_item(runtime, alice_id, "item-hand")
    _seed_item(runtime, alice_id, "item-expire")
    _seed_item(runtime, alice_id, "item-burn")

    fake = _FakeRpc()
    fake.blockhash = bridge_mod.b58encode(bytes([6]) * 32)
    fake.accounts[deposit] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": mint,
        "authority": signer.public_key,
        "amount": 0,
        "decimals": 9,
    }
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    assert fake.sends == []

    wrap_id = runtime.request_bridge_wrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-mint"),
        item_id="item-mint",
        wrap_class="solana_nft",
        client_request_id="mint-1",
    )

    def refuse(**_kwargs):
        return {"status": "wrap_custody_opened", "external_tx_ref": None}

    runtime.store_bridge_wrap_mint = refuse
    assert runtime.run_bridge_watcher_once(fake) == {"ok": True}
    assert fake.sends == []
    assert runtime.page_bridge_wraps(alice_id)["items"][0]["status"] == "wrap_custody_opened"
    runtime.store_bridge_wrap_mint = runtime_mod.SprawlNodeRuntime.store_bridge_wrap_mint.__get__(
        runtime,
        runtime_mod.SprawlNodeRuntime,
    )

    minted = runtime.run_bridge_watcher_once(fake)
    assert minted == {"ok": True}
    assert len(fake.sends) == 1
    page = runtime.page_bridge_wraps(alice_id)["items"][0]
    assert page["status"] == "wrap_pending_chain"
    assert page["external_asset_ref"] is None
    assert "signed_tx" not in page
    assert "signed_tx" not in page["metadata"]
    raw, message = _tx_message(fake.sends[0])
    assert bridge_mod.b58encode(raw[1:65]) == page["external_tx_ref"]
    assert page["metadata"]["chain_mint"] == bridge_mod.b58encode(message[36:68])
    assert page["metadata"]["chain_token_account"] == bridge_mod.b58encode(message[68:100])
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        stored_tx = conn.execute(
            "SELECT signed_tx FROM bridge_wraps WHERE wrap_id = ?",
            (wrap_id,),
        ).fetchone()[0]
    assert stored_tx == fake.sends[0]
    again = runtime.store_bridge_wrap_mint(
        wrap_id=wrap_id,
        external_tx_ref="second-signature",
        signed_tx="other-bytes",
        recent_blockhash=fake.blockhash,
        mint_address=page["metadata"]["chain_mint"],
        token_account=page["metadata"]["chain_token_account"],
    )
    assert again["external_tx_ref"] == page["external_tx_ref"]
    assert again["status"] == "wrap_pending_chain"

    resent = runtime.run_bridge_watcher_once(fake)
    assert resent == {"ok": True}
    assert fake.sends == [fake.sends[0], fake.sends[0]]
    fake.statuses[page["external_tx_ref"]] = {"err": None, "confirmationStatus": "confirmed"}
    waiting = runtime.run_bridge_watcher_once(fake)
    assert waiting == {"ok": True}
    assert runtime.page_bridge_wraps(alice_id)["items"][0]["status"] == "wrap_pending_chain"
    fake.statuses[page["external_tx_ref"]] = {"err": None, "confirmationStatus": "finalized"}
    held_wrap = runtime.run_bridge_watcher_once(fake)
    assert held_wrap == {"ok": True}
    assert runtime.page_bridge_wraps(alice_id)["items"][0]["status"] == "wrap_pending_chain"
    token_account = page["metadata"]["chain_token_account"]
    item_mint = page["metadata"]["chain_mint"]
    fake.accounts[token_account] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": item_mint,
        "authority": signer.public_key,
        "amount": 0,
        "decimals": 0,
    }
    mismatch = runtime.run_bridge_watcher_once(fake)
    assert mismatch == {"ok": True}
    assert runtime.page_bridge_wraps(alice_id)["items"][0]["status"] == "wrap_pending_chain"
    assert _possession(runtime, "item-mint") == ("custodian", "bridge_custody")
    fake.accounts[token_account]["amount"] = 1
    final_wrap = runtime.run_bridge_watcher_once(fake)
    assert final_wrap == {"ok": True}
    completed = runtime.page_bridge_wraps(alice_id)["items"][0]
    assert completed["status"] == "wrap_completed"
    assert completed["external_asset_ref"] == page["metadata"]["chain_mint"]
    assert _possession(runtime, "item-mint") == ("custodian", "bridge_custody")
    assert _event_count(runtime, "bridge.wrap_completed") == 1
    assert len(fake.sends) == 2
    runtime.run_bridge_watcher_once(fake)
    assert _event_count(runtime, "bridge.wrap_completed") == 1
    assert len(fake.sends) == 2
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM commerce_ledger_entries").fetchone()[0] == 0

    hand_id = runtime.request_bridge_wrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-hand"),
        item_id="item-hand",
        wrap_class="solana_nft",
        client_request_id="hand-1",
    )
    runtime.complete_bridge_wrap(hand_id, external_asset_ref="external-asset-1")
    hand_unwrap = runtime.request_bridge_unwrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-hand-unwrap"),
        wrap_id=hand_id,
        client_request_id="hand-unwrap",
    )
    skipped = runtime.run_bridge_watcher_once(fake)
    assert skipped == {"ok": True}
    assert len(fake.sends) == 2
    assert runtime._require_bridge_unwrap(hand_unwrap)["status"] == "unwrap_requested"
    runtime.complete_bridge_unwrap(hand_unwrap)
    assert _possession(runtime, "item-hand") == ("canonical_identity", "owner_inventory")

    burn_hash = bridge_mod.b58encode(bytes([9]) * 32)
    fake.blockhash = burn_hash
    token_account = completed["metadata"]["chain_token_account"]
    item_mint = completed["external_asset_ref"]
    fake.accounts[token_account] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": item_mint,
        "authority": signer.public_key,
        "amount": 1,
        "decimals": 0,
    }
    unwrap_id = runtime.request_bridge_unwrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-unwrap"),
        wrap_id=wrap_id,
        client_request_id="unwrap-1",
    )
    burned = runtime.run_bridge_watcher_once(fake)
    assert burned == {"ok": True}
    assert len(fake.sends) == 3
    assert fake.sends[2] != fake.sends[0]
    unwrap_page = runtime.page_bridge_unwraps(alice_id)["items"][-1]
    assert unwrap_page["unwrap_id"] == unwrap_id
    assert unwrap_page["status"] == "unwrap_pending_chain"
    assert "signed_tx" not in unwrap_page
    burn_raw, _burn_message = _tx_message(fake.sends[2])
    assert bridge_mod.b58encode(burn_raw[1:65]) == unwrap_page["external_tx_ref"]
    assert _possession(runtime, "item-mint") == ("custodian", "bridge_custody")
    resent_burn = runtime.run_bridge_watcher_once(fake)
    assert resent_burn == {"ok": True}
    assert fake.sends[3] == fake.sends[2]
    fake.statuses[unwrap_page["external_tx_ref"]] = {"err": None, "confirmationStatus": "finalized"}
    still_held = runtime.run_bridge_watcher_once(fake)
    assert still_held == {"ok": True}
    assert runtime._require_bridge_unwrap(unwrap_id)["status"] == "unwrap_pending_chain"
    assert _possession(runtime, "item-mint") == ("custodian", "bridge_custody")
    fake.accounts[token_account]["amount"] = 0
    released = runtime.run_bridge_watcher_once(fake)
    assert released == {"ok": True}
    assert runtime._require_bridge_unwrap(unwrap_id)["status"] == "unwrap_completed"
    assert _possession(runtime, "item-mint") == ("canonical_identity", "owner_inventory")
    assert _event_count(runtime, "bridge.unwrap_completed", unwrap_id) == 1
    sends_after_release = len(fake.sends)
    runtime.run_bridge_watcher_once(fake)
    assert _event_count(runtime, "bridge.unwrap_completed", unwrap_id) == 1
    assert len(fake.sends) == sends_after_release

    expire_hash = bridge_mod.b58encode(bytes([11]) * 32)
    fake.blockhash = expire_hash
    expire_id = runtime.request_bridge_wrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-expire"),
        item_id="item-expire",
        wrap_class="solana_nft",
        client_request_id="expire-1",
    )
    runtime.run_bridge_watcher_once(fake)
    expire_sig = runtime.page_bridge_wraps(alice_id)["items"][-1]["external_tx_ref"]
    assert runtime._require_bridge_wrap(expire_id)["status"] == "wrap_pending_chain"
    fake.valid[expire_hash] = False
    expired = runtime.run_bridge_watcher_once(fake)
    assert expired == {"ok": True}
    assert runtime._require_bridge_wrap(expire_id)["status"] == "wrap_failed"
    assert _possession(runtime, "item-expire") == ("canonical_identity", "owner_inventory")
    assert _event_count(runtime, "bridge.wrap_failed") == 1
    runtime.run_bridge_watcher_once(fake)
    assert _event_count(runtime, "bridge.wrap_failed") == 1
    assert fake.statuses.get(expire_sig) is None

    burn_fail_hash = bridge_mod.b58encode(bytes([12]) * 32)
    fake.blockhash = burn_fail_hash
    burn_wrap = runtime.request_bridge_wrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-burn"),
        item_id="item-burn",
        wrap_class="solana_nft",
        client_request_id="burn-1",
    )
    runtime.run_bridge_watcher_once(fake)
    burn_wrap_row = [item for item in runtime.page_bridge_wraps(alice_id)["items"] if item["wrap_id"] == burn_wrap][0]
    failed_token = burn_wrap_row["metadata"]["chain_token_account"]
    failed_mint = burn_wrap_row["metadata"]["chain_mint"]
    fake.accounts[failed_token] = {
        "program_id": bridge_mod.TOKEN_PROGRAM,
        "mint": failed_mint,
        "authority": signer.public_key,
        "amount": 1,
        "decimals": 0,
    }
    fake.statuses[burn_wrap_row["external_tx_ref"]] = {"err": None, "confirmationStatus": "finalized"}
    runtime.run_bridge_watcher_once(fake)
    failed_unwrap = runtime.request_bridge_unwrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-burn-unwrap"),
        wrap_id=burn_wrap,
        client_request_id="burn-unwrap",
    )
    runtime.run_bridge_watcher_once(fake)
    failed_sig = runtime._require_bridge_unwrap(failed_unwrap)["external_tx_ref"]
    fake.statuses[failed_sig] = {"err": {"InstructionError": [0, "Custom"]}, "confirmationStatus": "finalized"}
    rejected = runtime.run_bridge_watcher_once(fake)
    assert rejected == {"ok": True}
    assert runtime._require_bridge_unwrap(failed_unwrap)["status"] == "unwrap_failed"
    assert _possession(runtime, "item-burn") == ("custodian", "bridge_custody")
    assert _event_count(runtime, "bridge.unwrap_failed", failed_unwrap) == 1
    runtime.run_bridge_watcher_once(fake)
    assert _event_count(runtime, "bridge.unwrap_failed", failed_unwrap) == 1
    retried = runtime.request_bridge_unwrap(
        participant_id="alice-item",
        auth_proof=_login(runtime, alice_id, "alice-item-burn-retry"),
        wrap_id=burn_wrap,
        client_request_id="burn-retry",
    )
    assert retried != failed_unwrap


def test_watcher_holds_a_chain_error_until_the_commitment(tmp_path, monkeypatch, caplog):
    bridge_mod, runtime_mod = _modules()
    runtime = runtime_mod.SprawlNodeRuntime.from_config(_write_config(tmp_path))
    mint = bridge_mod.b58encode(bytes([3]) * 32)
    deposit = bridge_mod.b58encode(bytes([4]) * 32)
    destination = bridge_mod.b58encode(bytes([5]) * 32)
    secret = bridge_mod.b58encode(bytes(range(32)))
    signer = bridge_mod.load_signer(secret)
    monkeypatch.setenv("SPRAWL_SOLANA_RPC_URL", "http://127.0.0.1:9/rpc/test-token")
    monkeypatch.setenv("SPRAWL_BRIDGE_SIGNER_KEY", secret)
    _enable(runtime, mint=mint, deposit=deposit)
    alice_id = runtime.ensure_identity(display_name="Alice Early")
    _seed_item(runtime, alice_id, "item-early")
    deposit_id = runtime.observe_bridge_deposit(
        external_tx_ref="sig-early-credit",
        amount="1",
        subject_id=alice_id,
    )
    runtime.credit_bridge_deposit(deposit_id)
    withdrawal_id = runtime.request_bridge_withdrawal(
        participant_id="alice-early",
        auth_proof=_login(runtime, alice_id, "alice-early-w"),
        amount="1",
        destination_ref=destination,
        client_request_id="early-w",
    )
    wrap_id = runtime.request_bridge_wrap(
        participant_id="alice-early",
        auth_proof=_login(runtime, alice_id, "alice-early-wrap"),
        item_id="item-early",
        wrap_class="solana_nft",
        client_request_id="early-wrap",
    )

    class _EarlyRpc:
        def __init__(self) -> None:
            self.sends: list[str] = []
            self.reads: list[str] = []
            self.statuses: dict[str, dict] = {}
            self.accounts = {
                deposit: {
                    "program_id": bridge_mod.TOKEN_PROGRAM,
                    "mint": mint,
                    "authority": signer.public_key,
                    "amount": 1_000_000_000,
                    "decimals": 9,
                },
                destination: {
                    "program_id": bridge_mod.TOKEN_PROGRAM,
                    "mint": mint,
                    "authority": bridge_mod.b58encode(bytes([7]) * 32),
                    "amount": 0,
                    "decimals": 9,
                },
            }

        def newest_signature(self, address: str) -> str:
            return "sig-early-base"

        def signatures_until(self, address: str, until: str | None) -> list[str]:
            return []

        def signature_status(self, signature: str):
            return self.statuses.get(signature)

        def transaction(self, signature: str):
            self.reads.append(signature)
            return None

        def token_account(self, address: str):
            return self.accounts.get(address)

        def latest_blockhash(self) -> str:
            return bridge_mod.b58encode(bytes([6]) * 32)

        def blockhash_valid(self, blockhash: str) -> bool:
            return True

        def rent_exempt(self, space: int) -> int:
            return {82: 1_461_600, 165: 2_039_280}[space]

        def send(self, signed_tx: str) -> str:
            self.sends.append(signed_tx)
            return "submitted"

    fake = _EarlyRpc()
    sent = runtime.run_bridge_watcher_once(fake)
    assert sent == {"ok": True}
    assert len(fake.sends) == 2
    withdrawal_sig = runtime._require_bridge_withdrawal(withdrawal_id)["external_tx_ref"]
    wrap_sig = runtime._require_bridge_wrap(wrap_id)["external_tx_ref"]
    assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_sent"
    assert runtime._require_bridge_wrap(wrap_id)["status"] == "wrap_pending_chain"
    assert _possession(runtime, "item-early") == ("custodian", "bridge_custody")
    early_error = {"err": {"InstructionError": [0, "Custom"]}, "confirmationStatus": "confirmed"}
    fake.statuses[withdrawal_sig] = early_error
    fake.statuses[wrap_sig] = early_error
    caplog.set_level("WARNING")
    held = runtime.run_bridge_watcher_once(fake)
    assert held == {"ok": True}
    assert fake.reads == []
    assert len(fake.sends) == 2
    assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_sent"
    assert runtime._require_bridge_wrap(wrap_id)["status"] == "wrap_pending_chain"
    assert _possession(runtime, "item-early") == ("custodian", "bridge_custody")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
        released = conn.execute(
            "SELECT COUNT(*) FROM commerce_ledger_entries WHERE related_record_ref = ? AND entry_type = 'hold_released'",
            (withdrawal_id,),
        ).fetchone()[0]
    assert balance == "0"
    assert released == 0
    assert "bridge_withdrawal_not_landed" not in caplog.text
    assert "bridge_chain_account_mismatch" not in caplog.text

    committed_error = {"err": {"InstructionError": [0, "Custom"]}, "confirmationStatus": "finalized"}
    fake.statuses[withdrawal_sig] = committed_error
    fake.statuses[wrap_sig] = committed_error
    rejected = runtime.run_bridge_watcher_once(fake)
    assert rejected == {"ok": True}
    assert fake.reads == []
    assert runtime._require_bridge_withdrawal(withdrawal_id)["status"] == "withdrawal_failed"
    assert runtime._require_bridge_wrap(wrap_id)["status"] == "wrap_failed"
    assert _possession(runtime, "item-early") == ("canonical_identity", "owner_inventory")
    with sqlite3.connect(runtime.paths.runtime_db) as conn:
        balance = conn.execute("SELECT balance FROM commerce_accounts").fetchone()[0]
    assert balance == "1"
    assert _event_count(runtime, "bridge.withdrawal_failed", withdrawal_id) == 1
    assert _event_count(runtime, "bridge.wrap_failed", wrap_id) == 1
    runtime.run_bridge_watcher_once(fake)
    assert _event_count(runtime, "bridge.withdrawal_failed", withdrawal_id) == 1
    assert _event_count(runtime, "bridge.wrap_failed", wrap_id) == 1
    assert len(fake.sends) == 2
