"""Schedule reviewed updates for a standalone systemd user node."""

import argparse
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlparse

from sprawl_node_bootstrap import load_config, resolve_paths
from sprawl_node_update import ROOT, apply_candidate, check_checkout, check_storage, fetch_candidate, git
from sprawl_owner_settings import settings


def systemctl(*args):
    return subprocess.check_output(["systemctl", "--user", *args], text=True).strip()


def quote(value):
    value = str(value)
    if not value.isprintable():
        raise ValueError("Unsupported path")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


def units(config, service, at):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at):
        raise ValueError("Use HH:MM in local time")
    args = [sys.executable, Path(__file__).resolve(), "run", "--config", config,
            "--service", service]
    command = " ".join(map(quote, args))
    return {
        "service": f"""[Unit]
Description=Apply approved Sprawl node update

[Service]
Type=oneshot
UMask=0077
Environment=GIT_TERMINAL_PROMPT=0
ExecStart=:{command}
TimeoutStartSec=infinity
""",
        "timer": f"""[Unit]
Description=Sprawl node maintenance window

[Timer]
OnCalendar=*-*-* {at}:00
Persistent=false

[Install]
WantedBy=timers.target
""",
    }


def atomic_write(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        tmp.write(content)
    os.replace(tmp.name, path)


def schedule(action, config, service, at):
    name = "sprawl-update-" + hashlib.sha256(os.fsencode(ROOT)).hexdigest()[:16]
    timer = name + ".timer"
    directory = Path.home() / ".config/systemd/user"
    if action == "status":
        print(systemctl("list-timers", "--all", timer))
        print(systemctl("show", name + ".service", "-p", "Result", "-p", "ExecMainStatus"))
        return
    directory.mkdir(parents=True, exist_ok=True)
    if action == "remove":
        if (directory / timer).exists():
            systemctl("disable", "--now", timer)
        for ext in (".timer", ".service"):
            (directory / (name + ext)).unlink(missing_ok=True)
        systemctl("daemon-reload")
        return
    for ext, content in units(config, service, at).items():
        atomic_write(directory / (name + "." + ext), content)
    systemctl("daemon-reload")
    systemctl("enable", timer)
    systemctl("restart", timer)
    print(f"Installed {timer} daily at {at} local time. Logs: journalctl --user -u {name}.service")


def verify_service(service, config):
    pid = int(systemctl("show", service, "--property=MainPID", "--value"))
    if pid <= 0:
        raise ValueError("Node must be running under its user service")
    proc = Path(os.sep) / "proc" / str(pid)
    args = (proc / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
    if ((proc / "cwd").resolve() != ROOT or len(args) != 4
            or args[1:] != [os.fsencode(ROOT / "src" / "sprawl_node_server.py"), b"--config", os.fsencode(config)]):
        raise ValueError("Expected the standard node service with this checkout and absolute config")


def identity(config):
    home = check_storage(config)
    raw = load_config(config)
    paths = resolve_paths(raw, config_path=config)
    if any(not p.resolve().is_relative_to(home) for p in vars(paths).values()):
        raise ValueError("Scheduled backups require all node storage under sprawl_home")
    owner = str(raw.get("registry", {}).get("owner_identity_id") or "").strip()
    if not owner:
        raise ValueError("Set registry.owner_identity_id first")
    return home, owner


def backup(home, config, before):
    folder = Path(tempfile.mkdtemp(prefix="sprawl-backup-", dir=home.parent))
    print(f"Backup directory: {folder}", flush=True)
    with tarfile.open(folder / "snapshot.tar", "x") as archive:
        archive.add(config, "config.toml")
        def check_entry(entry):
            if entry.issym():
                raise ValueError("Scheduled backup requires self-contained storage without symlinks")
            return entry

        archive.add(home, "world", filter=check_entry)
        archive.add(ROOT, "checkout")
    (folder / "revision").write_text(before + "\n")


def health_identity(config):
    endpoint = urlparse(load_config(config).get("node", {}).get("endpoint") or "ws://127.0.0.1:9001")
    host = endpoint.hostname or "127.0.0.1"
    host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    connection = http.client.HTTPConnection(host, endpoint.port or 9001, timeout=2)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Node health check failed")
        data = json.loads(response.read(65537))
        if (not isinstance(data, dict) or data.get("ok") is not True
                or not isinstance(data.get("node_id"), str) or not data["node_id"]
                or not isinstance(data.get("signing_public_key"), str) or not data["signing_public_key"]):
            raise ValueError("Invalid node health response")
        return data["node_id"], data.get("signing_public_key")
    except http.client.HTTPException as exc:
        raise ValueError("Node health request failed") from exc
    finally:
        connection.close()


def stop_node(service):
    systemctl("stop", service)
    if systemctl("show", service, "--property=ActiveState", "--value") != "inactive":
        raise ValueError("Node did not stop cleanly")


def start_checked(service, config, expected):
    systemctl("start", service)
    # Type=simple may report started before the HTTP listener is ready.
    for attempt in range(20):
        try:
            verify_service(service, config)
            actual = health_identity(config)
        except (ValueError, OSError, subprocess.SubprocessError):
            if attempt == 19:
                raise
            time.sleep(0.25)
        else:
            if actual != expected:
                raise ValueError("Node identity changed after restart")
            return


def run(config, service, approval, commit=None):
    if commit is None:
        if not approval.exists():
            print("Waiting for a reviewed commit")
            return
        pin = json.loads(approval.read_text())
    elif approval.exists():
        raise ValueError("A scheduled approval exists. Use run for the approved release.")
    home, owner = identity(config)
    policy = settings(home, owner)
    if policy["mode"] == "manual" and not policy["pending"]:
        print("Waiting for owner request")
        return
    before = check_checkout()
    candidate = fetch_candidate(before)
    if commit is not None:
        if commit != candidate:
            raise ValueError("Expected the reviewed origin/main commit. Preview again.")
    elif pin != dict(config=str(config), owner=owner, service=service, before=before,
                     candidate=candidate):
        raise ValueError("Approval no longer matches. Preview and approve again.")
    if before == candidate:
        print("Already up to date:", before)
        return
    verify_service(service, config)
    prior_identity = health_identity(config)
    try:
        stop_node(service)
        backup(home, config, before)
        if identity(config) != (home, owner) or settings(home, owner) != policy:
            raise ValueError("Owner settings changed")
        apply_candidate(before, candidate)
    except Exception:
        systemctl("start", service)
        raise

    try:
        if commit is None:
            approval.unlink()
        start_checked(service, config, prior_identity)
    except Exception as failure:
        try:
            stop_node(service)
            if check_checkout() != candidate:
                raise ValueError("Checkout changed after update")
            # Restore only the fast-forward we performed. Never force local files.
            git("checkout", "--detach", "--no-overwrite-ignore", before)
            git("update-ref", "refs/heads/main", before, candidate)
            git("checkout", "--no-overwrite-ignore", "main")
            if check_checkout() != before:
                raise ValueError("Could not verify restored checkout")
            start_checked(service, config, prior_identity)
        except Exception as recovery:
            raise ValueError(f"Update failed ({failure}). Recovery unverified ({recovery}). "
                             "Inspect the service, checkout and backup.") from recovery
        raise ValueError(f"Update failed ({failure}). Restored and verified {before}.") from failure
    settings(home, owner, "complete")
    print("Updated to", candidate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "status", "remove", "approve", "run", "update"])
    parser.add_argument("commit", nargs="?")
    parser.add_argument("--config", default=os.getenv("SPRAWL_CONFIG"), type=Path)
    parser.add_argument("--service", default=os.getenv("SPRAWL_NODE_SERVICE_NAME", "sprawl-node.service"))
    parser.add_argument("--at", default="03:00")
    args = parser.parse_args()
    if (args.action in ("approve", "update")) != (args.commit is not None):
        parser.error("Only approve and update require a full commit ID")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*\.service", args.service):
        parser.error("Invalid node service")
    try:
        metadata = ROOT / ".git"
        if not metadata.is_dir() or metadata.is_symlink() or metadata.stat().st_uid != os.getuid():
            raise ValueError("Run as the owner of a standalone Git clone")
        approval = metadata / "sprawl-approved.json"
        with (metadata / "sprawl-update.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.action in ("status", "remove"):
                schedule(args.action, None, args.service, args.at)
                if args.action == "remove":
                    approval.unlink(missing_ok=True)
                elif approval.exists():
                    print("Approved:", json.loads(approval.read_text())["candidate"])
                return
            if not args.config:
                parser.error("Set SPRAWL_CONFIG or pass --config")
            config = args.config.expanduser().resolve(strict=True)
            if args.action in ("run", "update"):
                run(config, args.service, approval, args.commit)
                return
            before = check_checkout()
            home, owner = identity(config)
            verify_service(args.service, config)
            if args.action == "install":
                schedule("install", config, args.service, args.at)
            else:
                if args.commit == before or args.commit != fetch_candidate(before):
                    raise ValueError("Expected a new, reviewed origin/main tip")
                pin = dict(config=str(config), owner=owner, service=args.service,
                           before=before, candidate=args.commit)
                atomic_write(approval, json.dumps(pin))
                print("Approved:", args.commit)
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
