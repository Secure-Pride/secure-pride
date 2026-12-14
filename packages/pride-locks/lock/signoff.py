"""Signed sign-offs for kept scripts.

A person keeps a script by signing a small statement with their SSH key. The
statement names the script and fingerprints every file in it. A revoke is a
second signed statement for the same files, never an edit of the first.
Whether a script may run is worked out from the signed statements each time;
it is never stored.

Signatures are checked with OpenSSH's `ssh-keygen -Y verify` against an
allowed_signers file that the organisation controls. This module holds the
pure parts (statements, digests, verdicts) plus that one subprocess call.

Standard library only. Side effects: ssh_verifier() starts ssh-keygen as a
child process with a minimal environment. Nothing here writes files.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

NAMESPACE = "pride-locks"           # ssh-keygen -n: a signature for anything else won't count
STATEMENT_FORMAT = "pride-locks-sign-off/1"
DECISIONS = ("keep", "revoke")
SSH_KEYGEN = "/usr/bin/ssh-keygen"
SSH_TIMEOUT_SECONDS = 20
MAX_STATEMENT_BYTES = 64 * 1024
SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
STATEMENT_KEYS = {"format", "decision", "script", "version", "tree_sha256", "files", "reviewed"}

# A verifier takes (statement file, signature file) and returns the signer's
# name from allowed_signers, or None when the signature doesn't check out.
Verifier = Callable[[Path, Path], "str | None"]


@dataclass(frozen=True)
class SignOff:
    file: str
    signer: str
    decision: str
    script: str
    version: str
    tree_sha256: str


@dataclass(frozen=True)
class Verdict:
    may_run: bool
    state: str        # "kept", "revoked", "changed", "not signed"
    detail: str


# ── Statements ──────────────────────────────────────────────────────────────
def tree_digest(hashes: list[tuple[str, str]]) -> str:
    """One SHA-256 for a whole script folder, from its (path, sha256) pairs.
    Order-independent; a renamed, added or removed file changes it."""
    lines = "".join(f"{name}\0{digest}\n" for name, digest in sorted(hashes))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def make_statement(manifest: dict, hashes: list[tuple[str, str]], reviewed: str, decision: str = "keep") -> dict:
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {', '.join(DECISIONS)}")
    return {
        "format": STATEMENT_FORMAT,
        "decision": decision,
        "script": manifest["name"],
        "version": manifest["version"],
        "tree_sha256": tree_digest(hashes),
        "files": {name: digest for name, digest in sorted(hashes)},
        "reviewed": reviewed,
    }


def statement_text(statement: dict) -> str:
    """The exact bytes a person signs. One key per line, so the decision line
    is easy to read before signing."""
    return json.dumps(statement, indent=2, sort_keys=True) + "\n"


def parse_statement(text: str) -> dict:
    """Validate a statement. Raises ValueError with a plain reason."""
    if len(text.encode("utf-8")) > MAX_STATEMENT_BYTES:
        raise ValueError("statement is too large")
    statement = json.loads(text)
    if not isinstance(statement, dict) or set(statement) != STATEMENT_KEYS:
        raise ValueError("statement has the wrong fields")
    if statement["format"] != STATEMENT_FORMAT:
        raise ValueError(f"unknown statement format {statement['format']!r}")
    if statement["decision"] not in DECISIONS:
        raise ValueError(f"unknown decision {statement['decision']!r}")
    for key in ("script", "version", "reviewed"):
        if not isinstance(statement[key], str) or not statement[key]:
            raise ValueError(f"{key} must be a non-empty string")
    files = statement["files"]
    if not isinstance(files, dict) or not files:
        raise ValueError("files must list at least one file")
    if not all(isinstance(k, str) and isinstance(v, str) and SHA256_HEX.match(v) for k, v in files.items()):
        raise ValueError("files must map names to SHA-256 fingerprints")
    if statement["tree_sha256"] != tree_digest(list(files.items())):
        raise ValueError("tree_sha256 doesn't match the files listed")
    return statement


# ── Reading the sign-offs folder ────────────────────────────────────────────
def read_sign_offs(folder: Path, verify: Verifier) -> tuple[list[SignOff], list[str]]:
    """Every statement in `folder` with a valid signature, plus a plain note
    for each one that was skipped and why. Never raises for a bad file."""
    sign_offs: list[SignOff] = []
    skipped: list[str] = []
    if not folder.is_dir():
        return sign_offs, skipped
    for path in sorted(folder.glob("*.json")):
        signature = path.with_name(path.name + ".sig")
        if path.is_symlink() or signature.is_symlink():
            skipped.append(f"{path.name}: links are not accepted")
            continue
        if not signature.is_file():
            skipped.append(f"{path.name}: no signature file")
            continue
        try:
            statement = parse_statement(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as error:
            skipped.append(f"{path.name}: {error}")
            continue
        signer = verify(path, signature)
        if not signer:
            skipped.append(f"{path.name}: signature doesn't check out against allowed_signers")
            continue
        sign_offs.append(SignOff(path.name, signer, statement["decision"], statement["script"],
                                 statement["version"], statement["tree_sha256"]))
    return sign_offs, skipped


def verdict(sign_offs: list[SignOff], script: str, digest: str) -> Verdict:
    """May this exact copy of `script` run? A revoke for these files always
    wins, so a mistaken keep can be undone without editing any record."""
    for_script = [s for s in sign_offs if s.script == script]
    for_these_files = [s for s in for_script if s.tree_sha256 == digest]
    revokes = [s for s in for_these_files if s.decision == "revoke"]
    keeps = [s for s in for_these_files if s.decision == "keep"]
    if revokes:
        return Verdict(False, "revoked", f"revoked by {revokes[0].signer} ({revokes[0].file})")
    if keeps:
        return Verdict(True, "kept", f"kept by {keeps[0].signer}, version {keeps[0].version} ({keeps[0].file})")
    if any(s.decision == "keep" for s in for_script):
        return Verdict(False, "changed", "its files changed after it was signed; review and sign it again")
    return Verdict(False, "not signed", "no signed sign-off for this script")


# ── OpenSSH ─────────────────────────────────────────────────────────────────
def ssh_verifier(allowed_signers: Path, env: dict[str, str]) -> Verifier:
    """A Verifier backed by `ssh-keygen -Y`. The signer must be listed in
    allowed_signers, and the signature must be for the pride-locks namespace."""

    def run(args: list[str], stdin: bytes | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([SSH_KEYGEN, *args], input=stdin, capture_output=True, env=env,
                              timeout=SSH_TIMEOUT_SECONDS, check=False)

    def verify(statement: Path, signature: Path) -> str | None:
        if not allowed_signers.is_file():
            return None
        found = run(["-Y", "find-principals", "-s", str(signature), "-f", str(allowed_signers)])
        principals = found.stdout.decode("utf-8", "replace").split() if found.returncode == 0 else []
        for principal in principals:
            checked = run(["-Y", "verify", "-f", str(allowed_signers), "-I", principal,
                           "-n", NAMESPACE, "-s", str(signature)], stdin=statement.read_bytes())
            if checked.returncode == 0:
                return principal
        return None

    return verify
