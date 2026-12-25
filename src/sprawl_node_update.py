"""Preview or fast-forward a standalone node checkout without starting the node."""

import argparse
from pathlib import Path
import subprocess

from sprawl_node_bootstrap import load_config, resolve_paths

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args], text=True).strip()


def check_storage(config):
    config = config.expanduser().absolute()
    paths = resolve_paths(load_config(config), config_path=config)
    for path in (config, *vars(paths).values()):
        # Check both the configured location and any symlink destination.
        for location in (path, path.resolve()):
            if location.is_relative_to(ROOT) or ROOT.is_relative_to(location):
                raise ValueError(f"Keep configuration and state outside the checkout: {path}")
    for db in (paths.runtime_db, paths.registry_db):
        if not db.is_file() or not db.stat().st_size:
            raise ValueError(f"Missing or empty database: {db}")
    print(f"Existing home: {paths.sprawl_home}")
    return paths.sprawl_home


def check_checkout():
    if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise ValueError("Expected a standalone node repository")
    if git("symbolic-ref", "HEAD") != "refs/heads/main" or git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Expected a clean main branch")
    return git("rev-parse", "HEAD")


def fetch_candidate(before):
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin",
        "refs/heads/main:refs/remotes/origin/main")
    candidate = git("rev-parse", "refs/remotes/origin/main")
    git("merge-base", "--is-ancestor", before, candidate)
    return candidate


def apply_candidate(before, candidate):
    if check_checkout() != before or git("rev-parse", "refs/remotes/origin/main") != candidate:
        raise ValueError("Checkout changed during maintenance")
    git("merge", "--ff-only", "--no-overwrite-ignore", candidate)
    if git("rev-parse", "HEAD") != candidate:
        raise ValueError("Could not verify updated checkout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--apply", metavar="FULL_COMMIT")
    parser.add_argument("--maintenance", action="store_true",
                        help="Honor the owner policy for a host-approved release")
    args = parser.parse_args()
    if args.maintenance and not args.apply:
        parser.error("--maintenance requires --apply FULL_COMMIT")
    try:
        before = check_checkout()
        home = check_storage(args.config)
        if args.maintenance:
            from sprawl_owner_settings import settings
            owner = str(load_config(args.config).get("registry", {}).get("owner_identity_id") or "").strip()
            policy = settings(home, owner)
            if policy["mode"] == "manual" and not policy["pending"]:
                print("Waiting for the node owner to press Update.")
                return
        candidate = fetch_candidate(before)
        print(f"Current: {before}\nCandidate: {candidate}")
        if args.apply is None:
            return
        if args.apply != candidate or git("rev-parse", "HEAD") != before:
            raise ValueError("Revision changed. Preview again.")
        if before == candidate:
            return
        if args.maintenance and settings(home, owner) != policy:
            raise ValueError("Owner policy changed during fetch")
        apply_candidate(before, candidate)
        if args.maintenance:
            settings(home, owner, "complete")
        print("Checkout updated. No services started.")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
