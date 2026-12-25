import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "src" / "sprawl_node_update.py"


def git(path, *args):
    return subprocess.check_output(
        ["git", "-C", path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        text=True,
    ).strip()


@pytest.fixture
def installation(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "empty"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    origin, repo = tmp_path / "origin", tmp_path / "node"
    git(tmp_path, "init", "-b", "main", origin)
    origin_src = origin / "src"
    origin_src.mkdir()
    for script in (SCRIPT, SCRIPT.with_name("sprawl_node_bootstrap.py")):
        (origin_src / script.name).write_bytes(script.read_bytes())
    (origin / ".gitignore").write_text("__pycache__/\n")
    (origin / "server").write_text("old")
    git(origin, "add", ".")
    git(origin, "commit", "-m", "old")
    git(tmp_path, "clone", origin, repo)
    (origin / "server").write_text("new")
    git(origin, "commit", "-am", "new")
    config = tmp_path / "node.toml"
    config.write_text('[storage]\nsprawl_home = "world"\n')
    for name in ("registry/registry.sqlite", "runtime/runtime.sqlite", "plugins/manifests/game.json",
                 "rooms/build", "keys/node.key"):
        file = tmp_path / "world" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"preserve")
    return repo, config


@pytest.mark.parametrize("action", ["manual", "automatic", "update", "diverged"])
def test_owner_maintenance(installation, action):
    import shutil
    import runpy
    repo, config = installation
    module = SCRIPT.with_name("sprawl_owner_settings.py")
    shutil.copy(module, repo / "src" / module.name)
    git(repo, "add", f"src/{module.name}")
    git(repo, "commit", "-m", "local policy")
    origin = repo.parent / "origin"
    # Make the helper part of the common history for this test.
    git(origin, "fetch", repo, "main")
    git(origin, "merge", "--no-edit", "FETCH_HEAD")
    config.write_text(config.read_text() + '[registry]\nowner_identity_id="owner"\n')
    settings = runpy.run_path(str(module))["settings"]
    home = repo.parent / "world"
    settings(home, "owner", "automatic" if action == "diverged" else action)
    if action == "diverged":
        (repo / "server").write_text("custom")
        git(repo, "commit", "-am", "my changes")
    candidate = git(origin, "rev-parse", "HEAD")
    result = run(repo, config, "--maintenance", "--apply", candidate)
    assert (result.returncode == 0) == (action != "diverged"), result.stderr
    assert (repo / "server").read_text() == {"manual":"old", "diverged":"custom"}.get(action, "new")
    assert not settings(home, "owner")["pending"]
    assert settings(home, "new-owner") == {"mode":"manual", "pending":False}


def run(repo, config, *args):
    return subprocess.run([sys.executable, repo / "src" / SCRIPT.name, "--config", config, *args],
                          cwd=repo, text=True, capture_output=True)


def test_preview_and_apply(installation):
    repo, config = installation
    preview = run(repo, config)
    assert preview.returncode == 0, preview.stderr
    assert (repo / "server").read_text() == "old"
    revision = git(repo, "rev-parse", "origin/main")
    assert revision in preview.stdout
    applied = run(repo, config, "--apply", revision)
    assert applied.returncode == 0, applied.stderr
    assert (repo / "server").read_text() == "new"
    files = [p for p in (repo.parent / "world").rglob("*") if p.is_file()]
    assert len(files) == 5 and all(p.read_bytes() == b"preserve" for p in files)


@pytest.mark.parametrize("case", ["dirty", "internal", "missing", "wrong_commit", "override"])
def test_refuses_unsafe_update(installation, case):
    repo, config = installation
    revision = git(repo.parent / "origin", "rev-parse", "HEAD")
    if case == "dirty":
        (repo / "server").write_text("custom")
    elif case == "internal":
        config.rename(repo / "local.toml")
        config = repo / "local.toml"
    elif case == "missing":
        config.write_text('[storage]\nsprawl_home = "empty"\n')
    elif case == "override":
        (repo / "local.sqlite").touch()
        config.write_text(config.read_text() + 'runtime_db = "../node/local.sqlite"\n')
    else:
        revision = "a" * 40
    before = git(repo, "rev-parse", "HEAD")
    assert run(repo, config, "--apply", revision).returncode != 0
    assert git(repo, "rev-parse", "HEAD") == before
    assert not (repo.parent / "empty").exists()


@pytest.mark.parametrize("scenario", ["manual", "automatic", "backup_failure", "restart_failure", "dirty_failure", "recovery_failure", "changed_tip", "immediate", "wrong_node"])
def test_scheduler(installation, monkeypatch, scenario, capsys):
    import tarfile
    import sprawl_node_scheduler as scheduler
    import sprawl_node_update as updater
    from sprawl_owner_settings import settings

    repo, config = installation
    home = repo.parent / "world"
    config.write_text(config.read_text() + '[registry]\nowner_identity_id="owner"\n')
    monkeypatch.setenv("HOME", str(repo.parent))
    monkeypatch.setenv("SPRAWL_CONFIG", str(config))
    monkeypatch.setattr(scheduler, "ROOT", repo)
    monkeypatch.setattr(updater, "ROOT", repo)
    calls = []

    def control(*args):
        calls.append(args)
        return "inactive"

    monkeypatch.setattr(scheduler, "systemctl", control)
    with pytest.raises(ValueError):
        scheduler.verify_service("sprawl-node.service", config)
    monkeypatch.setattr(scheduler, "verify_service", lambda *_: None)

    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["scheduler", *args])
        scheduler.main()

    monkeypatch.setattr(scheduler, "health_identity", lambda _: ("node", "key"))
    calls.clear()
    if scenario in ("immediate", "wrong_node"):
        probes = []
        def probe(_config):
            probes.append(git(repo, "rev-parse", "HEAD"))
            return "node", "wrong" if scenario == "wrong_node" and probes[-1] == tip else "key"
        monkeypatch.setattr(scheduler, "health_identity", probe)
        before = git(repo, "rev-parse", "HEAD")
        tip = git(repo.parent / "origin", "rev-parse", "HEAD")
        cli("update", tip)
        assert not calls
        settings(home, "owner", "update")
        with pytest.raises(SystemExit):
            cli("update", "0" * 40)
        assert not calls
        if scenario == "wrong_node":
            monkeypatch.setattr(scheduler.time, "sleep", lambda _: None)
            with pytest.raises(SystemExit):
                cli("update", tip)
            assert probes[-1] == before and tip in probes
            assert git(repo, "rev-parse", "HEAD") == before
            assert calls.count(("start", "sprawl-node.service")) == 2
            assert settings(home, "owner")["pending"]
            assert list(repo.parent.glob("sprawl-backup-*/snapshot.tar"))
            return
        cli("update", tip)
        assert calls[0] == ("stop", "sprawl-node.service")
        assert calls[-1] == ("start", "sprawl-node.service")
        assert probes == [before, tip]
        assert git(repo, "rev-parse", "HEAD") == tip
        assert not settings(home, "owner")["pending"]
        assert not (repo / ".git/sprawl-approved.json").exists()
        snapshot, = repo.parent.glob("sprawl-backup-*/snapshot.tar")
        with tarfile.open(snapshot) as archive:
            assert archive.extractfile("checkout/server").read() == b"old"
        return

    cli("install", "--at", "04:15")
    directory = repo.parent / ".config/systemd/user"
    timer, = directory.glob("*.timer")
    assert "04:15:00" in timer.read_text()
    assert str(config) in timer.with_suffix(".service").read_text()
    assert ("enable", timer.name) in calls
    cli("status")
    cli("run")
    origin = repo.parent / "origin"
    cli("approve", git(origin, "rev-parse", "HEAD"))
    with pytest.raises(SystemExit):
        cli("update", git(origin, "rev-parse", "HEAD"))
    cli("run")
    stop = ("stop", "sprawl-node.service")
    assert stop not in calls
    settings(home, "owner", "automatic" if scenario == "automatic" else "update")
    if scenario == "changed_tip":
        git(origin, "commit", "--allow-empty", "-m", "later")
        with pytest.raises(SystemExit):
            cli("run")
        assert stop not in calls
    elif scenario in ("restart_failure", "dirty_failure", "recovery_failure"):
        before = git(repo, "rev-parse", "HEAD")
        def restart(*args):
            control(*args)
            if scenario == "recovery_failure" and args[0] == "start" and calls.count(args) == 2:
                raise OSError("recovery failed")
            if args[0] == "start" and (repo / "server").read_text() == "new":
                (home / "rooms/build").write_text("new data")
                if scenario == "dirty_failure":
                    (repo / "server").write_text("local edit")
                raise subprocess.CalledProcessError(1, "start")
            return "inactive"

        monkeypatch.setattr(scheduler, "systemctl", restart)
        with pytest.raises(SystemExit):
            cli("run")
        assert settings(home, "owner")["pending"]
        assert not (repo / ".git/sprawl-approved.json").exists()
        error = capsys.readouterr().err
        if scenario == "restart_failure":
            assert "Restored and verified" in error
        else:
            assert "Recovery unverified" in error
        assert (home / "rooms/build").read_text() == "new data"
        if scenario == "dirty_failure":
            assert (repo / "server").read_text() == "local edit"
            assert calls.count(("start", "sprawl-node.service")) == 1
        else:
            assert git(repo, "rev-parse", "HEAD") == before
            assert (repo / "server").read_text() == "old"
            assert calls.count(("start", "sprawl-node.service")) == 2
    elif scenario == "backup_failure":
        def fail(*args):
            raise OSError("disk full")
        monkeypatch.setattr(scheduler, "backup", fail)
        with pytest.raises(SystemExit):
            cli("run")
        assert calls[-1] == ("start", "sprawl-node.service")
        assert (repo / "server").read_text() == "old"
        assert settings(home, "owner")["pending"]
    else:
        cli("run")
        cli("run")
        assert calls.count(stop) == 1
        assert calls[-1] == ("start", "sprawl-node.service")
        assert (repo / "server").read_text() == "new"
        assert not settings(home, "owner")["pending"]
        snapshot, = repo.parent.glob("sprawl-backup-*/snapshot.tar")
        with tarfile.open(snapshot) as archive:
            assert archive.extractfile("checkout/server").read() == b"old"
            assert archive.extractfile("world/keys/node.key").read() == b"preserve"
    cli("remove")
    assert not timer.exists() and not timer.with_suffix(".service").exists()
    assert not (repo / ".git/sprawl-approved.json").exists()


def test_scheduler_service_and_unit_syntax(tmp_path, monkeypatch):
    import shutil
    import sprawl_node_scheduler as scheduler

    root = tmp_path / "node with spaces"
    root.mkdir()
    monkeypatch.setattr(scheduler, "ROOT", root)
    script = root / "src" / "sprawl_node_server.py"
    script.parent.mkdir()
    script.write_text("import time\nprint('ready', flush=True)\ntime.sleep(30)")
    config = tmp_path / "my %config$.toml"
    with subprocess.Popen([sys.executable, script, "--config", config], cwd=root,
                          stdout=subprocess.PIPE) as process:
        try:
            assert process.stdout.readline() == b"ready\n"
            monkeypatch.setattr(scheduler, "systemctl", lambda *_: str(process.pid))
            scheduler.verify_service("node.service", config)
            with pytest.raises(ValueError):
                scheduler.verify_service("node.service", tmp_path / "other")
        finally:
            process.terminate()
    if not shutil.which("systemd-analyze"):
        pytest.skip("systemd-analyze unavailable")
    files = []
    for ext, contents in scheduler.units(config, "node.service", "03:00").items():
        path = tmp_path / ("sprawl-update." + ext)
        path.write_text(contents)
        files.append(path)
    subprocess.run(["systemd-analyze", "verify", "--man=no", *files], check=True)


def test_update_health(tmp_path):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread
    import sprawl_node_scheduler as scheduler

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/health" else 404)
            self.end_headers()
            self.wfile.write(self.server.body)

    config = tmp_path / "config.toml"
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        config.write_text(f'[node]\nendpoint="ws://0.0.0.0:{server.server_port}"\n')
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            server.body = b'{"ok":true,"node_id":"one","signing_public_key":"key"}'
            assert scheduler.health_identity(config) == ("one", "key")
            for server.body in (b'{"ok":false,"node_id":"one"}', b'{"ok":true}',
                                b'{"ok":true,"node_id":"one"}', b'bad'):
                with pytest.raises(ValueError):
                    scheduler.health_identity(config)
        finally:
            server.shutdown()
            thread.join()
