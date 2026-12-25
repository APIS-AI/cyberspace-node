"""Solana bridge transport. Secrets stay in the environment and out of errors.

The watcher uses this module to read the chain, to sign one token transfer,
and to sign one item mint or one item burn. It does not choose whether a
withdrawal, wrap, or unwrap may leave the node. The runtime stores the
signature first, and only the stored bytes are broadcast.
A signature status does not by itself prove that the stored transfer,
mint, or burn landed.
"""

from __future__ import annotations

import base64
import ipaddress
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
MEMO_PROGRAM = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
SYSTEM_PROGRAM = "11111111111111111111111111111111"
RENT_SYSVAR = "SysvarRent111111111111111111111111111111111"
MINT_ACCOUNT_SPACE = 82
TOKEN_ACCOUNT_SPACE = 165
_ALPHABET = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_INDEX = {char: index for index, char in enumerate(_ALPHABET)}
_COMMITMENT_RANK = {"processed": 0, "confirmed": 1, "finalized": 2}
# One JSON-RPC body. A larger read is refused before it is parsed.
RPC_RESPONSE_LIMIT = 8 * 1024 * 1024


class BridgeRpcError(RuntimeError):
    pass


class BridgeSendError(BridgeRpcError):
    """The broadcast was refused. The stored signature stays where it is."""


@dataclass(frozen=True)
class DepositClassification:
    kind: str
    amount: str | None = None
    subject_id: str | None = None
    reason: str | None = None
    source: str | None = None


class BridgeSigner:
    def __init__(self, key: Ed25519PrivateKey, public_key: bytes) -> None:
        self._key = key
        self.public_bytes = public_key
        self.public_key = b58encode(public_key)

    def __repr__(self) -> str:
        return f"BridgeSigner(public_key={self.public_key})"

    def sign(self, message: bytes) -> bytes:
        return self._key.sign(message)


class SolanaRpc:
    def __init__(self, url: str, *, commitment: str, timeout: float = 10.0) -> None:
        if not rpc_url_ok(url) or commitment not in {"confirmed", "finalized"}:
            raise BridgeRpcError("bridge_not_configured")
        self._url = url
        self._commitment = commitment
        self._timeout = timeout

    def __repr__(self) -> str:
        return "SolanaRpc()"

    def newest_signature(self, address: str) -> str | None:
        page = self._signatures(address, limit=1, until=None, before=None)
        if not page:
            return None
        return page[0]

    def signatures_until(self, address: str, until: str | None) -> list[str]:
        """Newest first. `until` is excluded, matching getSignaturesForAddress."""
        collected: list[str] = []
        before: str | None = None
        for _ in range(20):
            page = self._signatures(address, limit=1000, until=until, before=before)
            if not page:
                return collected
            collected.extend(page)
            if len(page) < 1000:
                return collected
            before = page[-1]
        raise BridgeRpcError("bridge_rpc_unavailable")

    def transaction(self, signature: str) -> dict[str, Any] | None:
        result = self._call(
            "getTransaction",
            [
                signature,
                {
                    "encoding": "jsonParsed",
                    "commitment": self._commitment,
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        )
        if result is None:
            return None
        if not isinstance(result, dict):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return result

    def token_account(self, address: str) -> dict[str, Any] | None:
        result = self._call(
            "getAccountInfo",
            [address, {"encoding": "jsonParsed", "commitment": self._commitment}],
        )
        value = _rpc_value(result)
        if value is None:
            return None
        if not isinstance(value, dict):
            raise BridgeRpcError("bridge_rpc_unavailable")
        data = value.get("data")
        parsed = data.get("parsed") if isinstance(data, dict) else None
        info = parsed.get("info") if isinstance(parsed, dict) else None
        token_amount = info.get("tokenAmount") if isinstance(info, dict) else None
        amount = token_amount.get("amount") if isinstance(token_amount, dict) else None
        decimals = token_amount.get("decimals") if isinstance(token_amount, dict) else None
        if (
            not isinstance(info, dict)
            or not isinstance(amount, str)
            or not amount.isdigit()
            or isinstance(decimals, bool)
            or not isinstance(decimals, int)
            or not isinstance(info.get("mint"), str)
            or not isinstance(info.get("owner"), str)
            or not isinstance(value.get("owner"), str)
        ):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return {
            "program_id": value["owner"],
            "mint": info["mint"],
            "authority": info["owner"],
            "amount": int(amount),
            "decimals": decimals,
        }

    def rent_exempt(self, space: int) -> int:
        if isinstance(space, bool) or not isinstance(space, int) or space <= 0:
            raise BridgeRpcError("bridge_rpc_unavailable")
        result = self._call("getMinimumBalanceForRentExemption", [space])
        if isinstance(result, bool) or not isinstance(result, int) or result <= 0:
            raise BridgeRpcError("bridge_rpc_unavailable")
        return result

    def latest_blockhash(self) -> str:
        result = self._call("getLatestBlockhash", [{"commitment": self._commitment}])
        value = _rpc_value(result)
        blockhash = value.get("blockhash") if isinstance(value, dict) else None
        if not isinstance(blockhash, str) or not pubkey_ok(blockhash):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return blockhash

    def signature_status(self, signature: str) -> dict[str, Any] | None:
        result = self._call(
            "getSignatureStatuses",
            [[signature], {"searchTransactionHistory": True}],
        )
        value = _rpc_value(result)
        if not isinstance(value, list) or len(value) != 1:
            raise BridgeRpcError("bridge_rpc_unavailable")
        status = value[0]
        if status is None:
            return None
        if not isinstance(status, dict):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return {
            "err": status.get("err"),
            "confirmationStatus": status.get("confirmationStatus"),
        }

    def blockhash_valid(self, blockhash: str) -> bool:
        result = self._call(
            "isBlockhashValid",
            [blockhash, {"commitment": self._commitment}],
        )
        value = _rpc_value(result)
        if not isinstance(value, bool):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return value

    def send(self, signed_tx: str) -> str:
        try:
            result = self._call(
                "sendTransaction",
                [
                    signed_tx,
                    {
                        "encoding": "base64",
                        "skipPreflight": False,
                        "preflightCommitment": self._commitment,
                    },
                ],
            )
        except BridgeRpcError:
            raise BridgeSendError("bridge_send_failed") from None
        if not isinstance(result, str) or not result:
            raise BridgeSendError("bridge_send_failed")
        return result

    def _signatures(
        self,
        address: str,
        *,
        limit: int,
        until: str | None,
        before: str | None,
    ) -> list[str]:
        options: dict[str, Any] = {"limit": limit, "commitment": self._commitment}
        if until:
            options["until"] = until
        if before:
            options["before"] = before
        result = self._call("getSignaturesForAddress", [address, options])
        if result is None:
            return []
        if not isinstance(result, list):
            raise BridgeRpcError("bridge_rpc_unavailable")
        signatures: list[str] = []
        for item in result:
            signature = item.get("signature") if isinstance(item, dict) else None
            if not isinstance(signature, str) or not signature:
                raise BridgeRpcError("bridge_rpc_unavailable")
            signatures.append(signature)
        return signatures

    def _call(self, method: str, params: list[Any]) -> Any:
        body = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode("utf-8")
        request = urllib.request.Request(
            self._url,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read(RPC_RESPONSE_LIMIT + 1)
            if len(raw) > RPC_RESPONSE_LIMIT:
                raise BridgeRpcError("bridge_rpc_unavailable")
            payload = json.loads(raw.decode("utf-8"))
        except BridgeRpcError:
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, UnicodeError):
            raise BridgeRpcError("bridge_rpc_unavailable") from None
        if (
            not isinstance(payload, dict)
            or payload.get("error")
            or payload.get("id") != 1
        ):
            raise BridgeRpcError("bridge_rpc_unavailable")
        return payload.get("result")


def _loopback_host(hostname: str) -> bool:
    if hostname.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def rpc_url_ok(url: str) -> bool:
    if not isinstance(url, str) or not url or len(url) > 300:
        return False
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return False
    if parts.username or parts.password:
        return False
    # Plaintext RPC is only the local validator. A remote host has to be https.
    if parts.scheme == "http" and not _loopback_host(parts.hostname):
        return False
    return True


def pubkey_ok(value: str) -> bool:
    if not isinstance(value, str) or not 32 <= len(value) <= 44:
        return False
    try:
        return len(b58decode(value)) == 32
    except ValueError:
        return False


def signer_secret_ok(secret: str) -> bool:
    try:
        load_signer(secret)
    except ValueError:
        return False
    return True


def load_signer(secret: str) -> BridgeSigner:
    raw = _decode_secret(secret)
    key = Ed25519PrivateKey.from_private_bytes(raw[:32])
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    if len(raw) == 64 and raw[32:] != public:
        raise ValueError
    return BridgeSigner(key, public)


def signed_transfer_checked(
    *,
    signer: BridgeSigner,
    source: str,
    destination: str,
    mint: str,
    amount_units: int,
    decimals: int,
    blockhash: str,
) -> tuple[str, str]:
    """Return the base58 signature and the base64 legacy transaction."""
    if isinstance(amount_units, bool) or not isinstance(amount_units, int) or amount_units <= 0:
        raise ValueError
    if isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= 18:
        raise ValueError
    source_bytes = _require_pubkey(source)
    destination_bytes = _require_pubkey(destination)
    mint_bytes = _require_pubkey(mint)
    blockhash_bytes = _require_pubkey(blockhash)
    program_bytes = _require_pubkey(TOKEN_PROGRAM)
    keys = [
        signer.public_bytes,
        source_bytes,
        destination_bytes,
        mint_bytes,
        program_bytes,
    ]
    if len(set(keys)) != 5:
        raise ValueError
    data = bytes([12]) + int(amount_units).to_bytes(8, "little") + bytes([decimals])
    indexes = bytes(
        [
            keys.index(source_bytes),
            keys.index(mint_bytes),
            keys.index(destination_bytes),
            keys.index(signer.public_bytes),
        ]
    )
    instruction = (
        bytes([keys.index(program_bytes)])
        + _shortvec(4)
        + indexes
        + _shortvec(len(data))
        + data
    )
    message = (
        bytes([1, 0, 2])
        + _shortvec(len(keys))
        + b"".join(keys)
        + blockhash_bytes
        + _shortvec(1)
        + instruction
    )
    signature = signer.sign(message)
    if len(signature) != 64:
        raise ValueError
    raw = _shortvec(1) + signature + message
    return b58encode(signature), base64.b64encode(raw).decode("ascii")


def classify_deposit(
    tx: dict[str, Any],
    *,
    deposit_address: str,
    mint: str,
    decimals: int,
) -> DepositClassification:
    """Classify one jsonParsed transaction. This does not write and does not credit."""
    if not isinstance(tx, dict):
        return DepositClassification("hold", reason="incomplete")
    meta = tx.get("meta")
    message = (tx.get("transaction") or {}).get("message") if isinstance(tx.get("transaction"), dict) else None
    if not isinstance(meta, dict):
        return DepositClassification("hold", reason="incomplete")
    if meta.get("err"):
        return DepositClassification("ignore")
    if not isinstance(message, dict):
        return DepositClassification("hold", reason="incomplete")
    keys = _account_keys(message)
    if not keys:
        return DepositClassification("hold", reason="incomplete")
    transfers, malformed = _inbound_transfers(tx, deposit_address)
    if malformed:
        return DepositClassification("reject", reason="invalid_amount")
    if not transfers:
        return DepositClassification("ignore")
    unique: list[tuple[str, str, str, int]] = []
    for item in transfers:
        identity = (item["source"], item["amount"], item["mint"], item["decimals"])
        if identity not in unique:
            unique.append(identity)
    if len(unique) != 1:
        return DepositClassification("reject", reason="ambiguous_transfer")
    transfer = transfers[0]
    if transfer["mint"] != mint or transfer["decimals"] != decimals:
        reason = "mint_mismatch" if transfer["mint"] != mint else "invalid_amount"
        return DepositClassification("reject", reason=reason)
    try:
        index = keys.index(deposit_address)
    except ValueError:
        return DepositClassification("reject", reason="amount_conflict")
    post = _indexed_amount(meta.get("postTokenBalances"), index, mint)
    if post is None:
        return DepositClassification("reject", reason="amount_conflict")
    pre = _indexed_amount(meta.get("preTokenBalances"), index, mint)
    if pre is None:
        pre = 0
    if post - pre != int(transfer["amount"]):
        return DepositClassification("reject", reason="amount_conflict")
    memos = _memos(tx)
    if len(memos) != 1 or not memos[0] or len(memos[0]) > 200:
        return DepositClassification("reject", reason="missing_subject")
    try:
        amount = format_token_amount(int(transfer["amount"]), decimals)
    except ValueError:
        return DepositClassification("reject", reason="invalid_amount")
    return DepositClassification(
        "credit",
        amount=amount,
        subject_id=memos[0],
        source=str(transfer["source"]),
    )


def landed_withdrawal(
    tx: dict[str, Any] | None,
    *,
    source: str,
    destination: str,
    mint: str,
    amount_units: int,
    decimals: int,
) -> bool | None:
    """True when this parsed transaction moved exactly that amount out of custody.

    None means the chain read is missing or incomplete. False means it does
    not match. This does not write.
    """
    if (
        isinstance(amount_units, bool)
        or not isinstance(amount_units, int)
        or amount_units <= 0
        or isinstance(decimals, bool)
        or not isinstance(decimals, int)
        or decimals < 0
    ):
        return False
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta")
    message = (tx.get("transaction") or {}).get("message") if isinstance(tx.get("transaction"), dict) else None
    if not isinstance(meta, dict) or not isinstance(message, dict):
        return None
    if meta.get("err"):
        return False
    keys = _account_keys(message)
    if not keys:
        return None
    transfers, malformed = _outbound_transfers(tx, source, destination)
    if malformed or not transfers:
        return False
    unique: list[tuple[str, str, int]] = []
    for item in transfers:
        identity = (item["amount"], item["mint"], item["decimals"])
        if identity not in unique:
            unique.append(identity)
    if len(unique) != 1:
        return False
    transfer = transfers[0]
    if (
        transfer["mint"] != mint
        or transfer["decimals"] != decimals
        or int(transfer["amount"]) != amount_units
    ):
        return False
    try:
        source_index = keys.index(source)
        destination_index = keys.index(destination)
    except ValueError:
        return False
    source_post = _indexed_amount(meta.get("postTokenBalances"), source_index, mint)
    source_pre = _indexed_amount(meta.get("preTokenBalances"), source_index, mint)
    dest_post = _indexed_amount(meta.get("postTokenBalances"), destination_index, mint)
    dest_pre = _indexed_amount(meta.get("preTokenBalances"), destination_index, mint)
    if None in {source_post, source_pre, dest_post}:
        return None
    # A destination account created in this transaction has no pre balance.
    if dest_pre is None:
        dest_pre = 0
    if source_pre - source_post != amount_units or dest_post - dest_pre != amount_units:
        return False
    return True


def _outbound_transfers(
    tx: dict[str, Any],
    source: str,
    destination: str,
) -> tuple[list[dict[str, Any]], bool]:
    transfers: list[dict[str, Any]] = []
    for instruction in _iter_instructions(tx):
        program = instruction.get("program")
        program_id = instruction.get("programId")
        if program != "spl-token" and program_id != TOKEN_PROGRAM:
            continue
        parsed = instruction.get("parsed")
        if not isinstance(parsed, dict) or parsed.get("type") not in {"transfer", "transferChecked"}:
            continue
        info = parsed.get("info")
        if not isinstance(info, dict):
            return [], True
        if info.get("source") != source or info.get("destination") != destination:
            return [], True
        token_amount = info.get("tokenAmount") if isinstance(info.get("tokenAmount"), dict) else {}
        amount = token_amount.get("amount", info.get("amount"))
        transfer_mint = info.get("mint")
        raw_decimals = token_amount.get("decimals")
        if not isinstance(amount, str) or not amount.isdigit() or not isinstance(transfer_mint, str):
            return [], True
        if isinstance(raw_decimals, bool) or not isinstance(raw_decimals, int):
            return [], True
        transfers.append({"amount": amount, "mint": transfer_mint, "decimals": raw_decimals})
    return transfers, False


def format_token_amount(units: int, decimals: int) -> str:
    if units <= 0 or decimals < 0:
        raise ValueError
    text = format(Decimal(units) / (Decimal(10) ** decimals), f".{decimals}f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def commitment_met(status: str | None, required: str) -> bool:
    if status not in _COMMITMENT_RANK or required not in _COMMITMENT_RANK:
        return False
    return _COMMITMENT_RANK[status] >= _COMMITMENT_RANK[required]


def b58encode(raw: bytes) -> str:
    zeros = 0
    for byte in raw:
        if byte != 0:
            break
        zeros += 1
    value = int.from_bytes(raw, "big")
    chars = bytearray()
    while value:
        value, remainder = divmod(value, 58)
        chars.append(_ALPHABET[remainder])
    chars.reverse()
    return ("1" * zeros) + chars.decode("ascii")


def b58decode(text: str) -> bytes:
    if not isinstance(text, str) or not text or len(text) > 128:
        raise ValueError
    try:
        encoded = text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError from exc
    value = 0
    for char in encoded:
        try:
            value = value * 58 + _INDEX[char]
        except KeyError as exc:
            raise ValueError from exc
    zeros = 0
    for char in text:
        if char != "1":
            break
        zeros += 1
    body = value.to_bytes((value.bit_length() + 7) // 8, "big") if value else b""
    return (b"\x00" * zeros) + body


def _decode_secret(secret: str) -> bytes:
    if not isinstance(secret, str) or not secret or len(secret) > 512:
        raise ValueError
    if secret[0] == "[":
        try:
            parsed = json.loads(secret)
        except json.JSONDecodeError as exc:
            raise ValueError from exc
        if (
            not isinstance(parsed, list)
            or len(parsed) not in {32, 64}
            or any(
                isinstance(item, bool) or not isinstance(item, int) or item < 0 or item > 255
                for item in parsed
            )
        ):
            raise ValueError
        return bytes(parsed)
    raw = b58decode(secret)
    if len(raw) not in {32, 64}:
        raise ValueError
    return raw


def _require_pubkey(value: str) -> bytes:
    raw = b58decode(value)
    if len(raw) != 32:
        raise ValueError
    return raw


def _shortvec(value: int) -> bytes:
    if value < 0 or value > 0xFFFF:
        raise ValueError
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
            continue
        out.append(byte)
        return bytes(out)


def _rpc_value(result: Any) -> Any:
    if not isinstance(result, dict) or "value" not in result:
        raise BridgeRpcError("bridge_rpc_unavailable")
    return result["value"]


def _account_keys(message: dict[str, Any]) -> list[str]:
    keys: list[str] = []
    for entry in message.get("accountKeys") or []:
        if isinstance(entry, str):
            keys.append(entry)
            continue
        if isinstance(entry, dict) and isinstance(entry.get("pubkey"), str):
            keys.append(entry["pubkey"])
            continue
        return []
    return keys


def _iter_instructions(tx: dict[str, Any]) -> list[dict[str, Any]]:
    message = tx["transaction"]["message"]
    items = [item for item in (message.get("instructions") or []) if isinstance(item, dict)]
    meta = tx.get("meta") if isinstance(tx.get("meta"), dict) else {}
    for group in meta.get("innerInstructions") or []:
        if not isinstance(group, dict):
            continue
        items.extend(item for item in (group.get("instructions") or []) if isinstance(item, dict))
    return items


def _inbound_transfers(
    tx: dict[str, Any],
    deposit_address: str,
) -> tuple[list[dict[str, Any]], bool]:
    transfers: list[dict[str, Any]] = []
    for instruction in _iter_instructions(tx):
        program = instruction.get("program")
        program_id = instruction.get("programId")
        if program != "spl-token" and program_id != TOKEN_PROGRAM:
            continue
        parsed = instruction.get("parsed")
        if not isinstance(parsed, dict) or parsed.get("type") not in {"transfer", "transferChecked"}:
            continue
        info = parsed.get("info")
        if not isinstance(info, dict) or info.get("destination") != deposit_address:
            continue
        token_amount = info.get("tokenAmount") if isinstance(info.get("tokenAmount"), dict) else {}
        amount = token_amount.get("amount", info.get("amount"))
        mint = info.get("mint")
        raw_decimals = token_amount.get("decimals")
        if not isinstance(amount, str) or not amount.isdigit() or not isinstance(info.get("source"), str):
            return [], True
        if mint is None:
            mint = _mint_for_destination(tx, deposit_address)
        if not isinstance(mint, str):
            return [], True
        if isinstance(raw_decimals, bool) or not isinstance(raw_decimals, int):
            raw_decimals = _decimals_for_destination(tx, deposit_address, mint)
        if isinstance(raw_decimals, bool) or not isinstance(raw_decimals, int):
            return [], True
        transfers.append(
            {
                "source": info["source"],
                "amount": amount,
                "mint": mint,
                "decimals": raw_decimals,
            }
        )
    return transfers, False


def _mint_for_destination(tx: dict[str, Any], deposit_address: str) -> str | None:
    keys = _account_keys(tx["transaction"]["message"])
    try:
        index = keys.index(deposit_address)
    except ValueError:
        return None
    for entry in (tx.get("meta") or {}).get("postTokenBalances") or []:
        if isinstance(entry, dict) and entry.get("accountIndex") == index and isinstance(entry.get("mint"), str):
            return entry["mint"]
    return None


def _decimals_for_destination(tx: dict[str, Any], deposit_address: str, mint: str) -> int | None:
    keys = _account_keys(tx["transaction"]["message"])
    try:
        index = keys.index(deposit_address)
    except ValueError:
        return None
    for entry in (tx.get("meta") or {}).get("postTokenBalances") or []:
        if not isinstance(entry, dict) or entry.get("accountIndex") != index or entry.get("mint") != mint:
            continue
        ui = entry.get("uiTokenAmount")
        decimals = ui.get("decimals") if isinstance(ui, dict) else None
        if isinstance(decimals, bool) or not isinstance(decimals, int):
            return None
        return decimals
    return None


def _memos(tx: dict[str, Any]) -> list[str]:
    memos: list[str] = []
    for instruction in _iter_instructions(tx):
        program = instruction.get("program")
        program_id = instruction.get("programId")
        if program != "spl-memo" and program_id != MEMO_PROGRAM:
            continue
        parsed = instruction.get("parsed")
        if isinstance(parsed, str):
            memos.append(parsed.strip())
            continue
        if isinstance(parsed, dict) and isinstance(parsed.get("memo"), str):
            memos.append(parsed["memo"].strip())
            continue
        memos.append("")
    return memos


def _indexed_amount(entries: Any, index: int, mint: str) -> int | None:
    found: list[int] = []
    for entry in entries or []:
        if not isinstance(entry, dict) or entry.get("accountIndex") != index or entry.get("mint") != mint:
            continue
        ui = entry.get("uiTokenAmount")
        amount = ui.get("amount") if isinstance(ui, dict) else None
        if not isinstance(amount, str) or not amount.isdigit():
            return None
        found.append(int(amount))
    if len(found) != 1:
        return None
    return found[0]


def _fresh_signer() -> BridgeSigner:
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return BridgeSigner(key, public)


def _create_account_data(lamports: int, space: int, owner: bytes) -> bytes:
    return (0).to_bytes(4, "little") + int(lamports).to_bytes(8, "little") + int(space).to_bytes(8, "little") + owner


def _legacy_transaction(
    *,
    writable_signers: list[BridgeSigner],
    writable: list[bytes],
    readonly: list[bytes],
    instructions: list[tuple[bytes, list[bytes], bytes]],
    blockhash: str,
) -> tuple[str, str]:
    if not writable_signers or not instructions:
        raise ValueError
    signer_keys = [signer.public_bytes for signer in writable_signers]
    keys = signer_keys + list(writable) + list(readonly)
    if len(set(keys)) != len(keys):
        raise ValueError
    blockhash_bytes = _require_pubkey(blockhash)
    compiled = bytearray()
    for program, accounts, data in instructions:
        if program not in keys or not accounts:
            raise ValueError
        compiled.append(keys.index(program))
        compiled += _shortvec(len(accounts))
        for account in accounts:
            if account not in keys:
                raise ValueError
            compiled.append(keys.index(account))
        compiled += _shortvec(len(data))
        compiled += data
    message = (
        bytes([len(writable_signers), 0, len(readonly)])
        + _shortvec(len(keys))
        + b"".join(keys)
        + blockhash_bytes
        + _shortvec(len(instructions))
        + bytes(compiled)
    )
    signatures = [signer.sign(message) for signer in writable_signers]
    if any(len(signature) != 64 for signature in signatures):
        raise ValueError
    raw = _shortvec(len(signatures)) + b"".join(signatures) + message
    return b58encode(signatures[0]), base64.b64encode(raw).decode("ascii")


def signed_item_mint(
    *,
    signer: BridgeSigner,
    blockhash: str,
    mint_rent: int,
    account_rent: int,
) -> tuple[str, str, str, str]:
    """Sign a new 0-decimal mint of supply 1. Returns signature, tx, mint, token account."""
    if isinstance(mint_rent, bool) or not isinstance(mint_rent, int) or mint_rent <= 0:
        raise ValueError
    if isinstance(account_rent, bool) or not isinstance(account_rent, int) or account_rent <= 0:
        raise ValueError
    mint = _fresh_signer()
    token_account = _fresh_signer()
    system = _require_pubkey(SYSTEM_PROGRAM)
    program = _require_pubkey(TOKEN_PROGRAM)
    rent = _require_pubkey(RENT_SYSVAR)
    init_mint = bytes([0, 0]) + signer.public_bytes + bytes([0])
    mint_to = bytes([7]) + (1).to_bytes(8, "little")
    signature, encoded = _legacy_transaction(
        writable_signers=[signer, mint, token_account],
        writable=[],
        readonly=[system, program, rent],
        instructions=[
            (system, [signer.public_bytes, mint.public_bytes], _create_account_data(mint_rent, MINT_ACCOUNT_SPACE, program)),
            (
                system,
                [signer.public_bytes, token_account.public_bytes],
                _create_account_data(account_rent, TOKEN_ACCOUNT_SPACE, program),
            ),
            (program, [mint.public_bytes, rent], init_mint),
            (program, [token_account.public_bytes, mint.public_bytes, signer.public_bytes, rent], bytes([1])),
            (program, [mint.public_bytes, token_account.public_bytes, signer.public_bytes], mint_to),
        ],
        blockhash=blockhash,
    )
    return signature, encoded, mint.public_key, token_account.public_key


def signed_item_burn(
    *,
    signer: BridgeSigner,
    mint: str,
    token_account: str,
    blockhash: str,
) -> tuple[str, str]:
    """Sign a burn of supply 1. Returns the fee-payer signature and the transaction."""
    mint_bytes = _require_pubkey(mint)
    token_bytes = _require_pubkey(token_account)
    program = _require_pubkey(TOKEN_PROGRAM)
    if signer.public_bytes in {mint_bytes, token_bytes} or mint_bytes == token_bytes:
        raise ValueError
    data = bytes([8]) + (1).to_bytes(8, "little")
    return _legacy_transaction(
        writable_signers=[signer],
        writable=[token_bytes, mint_bytes],
        readonly=[program],
        instructions=[(program, [token_bytes, mint_bytes, signer.public_bytes], data)],
        blockhash=blockhash,
    )
