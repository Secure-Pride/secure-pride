#!/usr/bin/env python3
"""Compare a Cloudflare Pages deployment's file manifest with git revisions.

Pure read: it reads a manifest file and `git show`s blobs. It changes nothing,
calls no network, and needs one third-party package (`blake3`).

Cloudflare Pages names each uploaded file by
    blake3(base64(file bytes) + extension-without-dot).hex()[:32]
(the hashing wrangler uses for `pages deploy`). If a revision's blob hashes to
the manifest value, the deployed file is byte-identical to that revision.

Usage:
    python3 -I verify_pages_deployment.py REPO_DIR MANIFEST.tsv REV [REV ...]

REPO_DIR   a clone of Secure-Pride/secure-pride-design (deep enough to hold REV)
MANIFEST   tab-separated `pages_hash<TAB>/path` lines; the first two columns of
           deployment-manifest.tsv in this folder work as-is
REV        git revisions to compare, e.g. 8d4ff94 HEAD
The deployed root is the repo's `project/` folder (wrangler.toml
pages_build_output_dir), so `/index.html` maps to `project/index.html`.
"""
import base64
import os
import subprocess
import sys

import blake3


def pages_hash(data: bytes, path: str) -> str:
    """Return the 32-hex Pages asset key for one file's bytes."""
    extension = os.path.splitext(path)[1].lstrip(".")
    return blake3.blake3(base64.b64encode(data) + extension.encode()).hexdigest()[:32]


def read_manifest(manifest_path: str) -> dict:
    """Map each deployed path to its Pages hash, skipping a header row."""
    deployed = {}
    with open(manifest_path, encoding="utf-8") as handle:
        for line in handle:
            columns = line.rstrip("\n").split("\t")
            if len(columns) < 2 or not columns[1].startswith("/"):
                continue
            deployed[columns[1]] = columns[0]
    return deployed


def blob(repo: str, revision: str, path: str):
    """Return the file's bytes at a revision, or None when git has no such file.

    Absence is decided by `git ls-tree`, not by `git show` failing, so a blob
    that is listed but unreadable (corrupt object, missing pack) stops the run
    with git's own error instead of being reported as "not in git".
    """
    spec = f"project{path}"
    listed = subprocess.run(
        ["git", "-C", repo, "ls-tree", "--name-only", revision, "--", spec],
        capture_output=True, text=True,
    )
    if listed.returncode != 0:
        sys.exit(f"git ls-tree failed for {revision}: {listed.stderr.strip()}")
    if listed.stdout.strip() != spec:
        return None
    shown = subprocess.run(["git", "-C", repo, "show", f"{revision}:{spec}"], capture_output=True)
    if shown.returncode != 0:
        sys.exit(f"git could not read {spec} at {revision}: {shown.stderr.decode(errors='replace').strip()}")
    return shown.stdout


def compare(repo: str, deployed: dict, revision: str) -> dict:
    """Sort deployed paths into identical / differ / not-in-git for one revision."""
    report = {"identical": [], "differ": [], "not_in_git": []}
    for path, expected in sorted(deployed.items()):
        data = blob(repo, revision, path)
        if data is None:
            report["not_in_git"].append(path)
        elif pages_hash(data, path) == expected:
            report["identical"].append(path)
        else:
            report["differ"].append(path)
    return report


def main(argv: list) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    repo, manifest_path, revisions = argv[1], argv[2], argv[3:]
    deployed = read_manifest(manifest_path)
    for revision in revisions:
        report = compare(repo, deployed, revision)
        print(
            f"== {revision}: {len(report['identical'])} identical, "
            f"{len(report['differ'])} differ, {len(report['not_in_git'])} not in git"
        )
        for key in ("differ", "not_in_git"):
            for path in report[key]:
                print(f"   {key}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
