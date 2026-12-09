# DECISION-020: pride-locks slice 3, a signed sign-off before a kept script can run

**Status**: Accepted. Lands with pride-locks slice 3.
**Date**: 2026-12-09
**Category**: Security | Architecture
**Decision ID**: DECISION-020
**Authority**: Charter Tier 2 (an identity and signing decision: document, then act). It carries out slice 3 of [DECISION-018](DECISION-018.md), on the founder's direction of 2026-12-09 to ship each slice as soon as the last one lands. It narrows slice 3's scope; see "Scope change" below.

## Context

Slice 2 lets an AI agent write draft scripts. A draft passes the automatic review in a box that can't see the inbox, and the review sheet ends with a checklist for a person. Until now nothing recorded that a person actually kept a script, or stopped a changed copy from running. The main threat from DECISION-019 still applies: a hijacked agent writes a script that looks useful but does harm later. The person's decision has to be the thing that lets a script run, and it has to bind to the exact files they read.

## Scope change

DECISION-018 listed three parts for slice 3: a signed sign-off, tiers for what a script may touch, and redaction of what goes to the AI provider. This slice ships the signed sign-off only, because it is the part every kept script needs today.

- **Tiers wait** until a script can touch something beyond its inbox and outbox. Every script in this version declares `"network": false` and reads one folder, so there is one tier, and a tier table would describe nothing.
- **Redaction waits for slice 3b.** It changes the gatekeeper, which slice 2 has only just proven in CI, and it needs its own threat model (what counts as private in a task, and what breaks if it is removed).

## Options considered

**Option A: Verify signatures with OpenSSH's `ssh-keygen -Y verify` inside the box.** Chosen.
- Pros: a maintained, widely reviewed tool; the same signing people already use for Git commits; works with keys people already have, including hardware-backed `sk-` keys; an `allowed_signers` file is plain text an organisation can read.
- Cons: adds the `openssh-client` package to the box image (more code the image scan must pass); `ssh-keygen` refuses to start for a user id with no account in the box, so a kept script must run as the box's own user (10001).

**Option B: Verify Ed25519 signatures in pure Python inside the box.**
- Pros: no new package; keeps the box standard-library only.
- Cons: hand-written signature checking is exactly the code this project shouldn't own; it would need its own test vectors and review.

**Option C: Verify on the host before starting the box.**
- Pros: nothing new in the image.
- Cons: the check would sit outside the lock, so anyone starting the container another way would skip it. The rule has to live where the script runs.

## Decision

We chose **Option A**.

- `review` and `review-new` write `NAME.sign-off.json` beside the review sheet when every automatic check passes. It names the script and version and lists a SHA-256 fingerprint for every file, plus one fingerprint over all of them.
- A person keeps the script with `tools/sign-off.sh keep NAME KEY` on their own machine. It copies the draft into `kept/NAME` and signs the statement with `ssh-keygen -Y sign -n pride-locks`. The box never sees a private key.
- `run NAME` for a kept script copies it into scratch space, fingerprints the copy, and runs the copy only if a statement signed by a key in `sign-offs/allowed_signers` covers those exact files and no signed revoke covers them. Checking the copy means a file changed after the check can't be what runs.
- A revoke is a new signed statement (`tools/sign-off.sh revoke FILE KEY`). Nothing is edited or deleted, and a revoke always wins over a keep for the same files. Whether a script may run is worked out from the statements each time; it is never stored.
- `kept/` and `sign-offs/` are mounted read-only into the lock. The agent's box mounts neither, so nothing an agent writes can keep or approve a script.
- A kept script can't take the name of a library script.

## Rationale

- **Alignment with Secure Pride values**: the organisation's own person decides what runs, on their own machine, with a key they control. No account, service or network is involved.
- **Trade-offs accepted**: a bigger image; kept scripts run as uid 10001 only; signing needs a terminal and an SSH key. Library scripts that ship in the image stay unsigned, because they are reviewed in this repository's pull requests and built into the image.
- **Risks mitigated**: a draft changed after review (fingerprints no longer match), a kept copy edited later (same), a forged or unlisted signature (`ssh-keygen` refuses it), a signature made for another purpose such as a Git commit (wrong namespace), and a mistaken keep (revoke).
- **Risks that remain**: whoever can write `sign-offs/allowed_signers` decides whose signatures count, so it must be protected like a key. A plain `ssh-keygen -Y verify` doesn't prove a hardware key was touched. The person signing still has to read the script; a signature records their decision, it doesn't make the script safe.
- **Success criteria**: CI shows a kept script refused while unsigned, after a file changes, and after a revoke, and running once it is signed. The signature tests run against the real `ssh-keygen` in CI.

## Data flows

No new ones. Statements hold script names, versions and file fingerprints. No user data, no SOGI data, nothing leaves the machine.

## Implementation Plan

- `lock/signoff.py` (statements, fingerprints, verdicts, the `ssh-keygen` call) and `lock/run.py` (`run` and `list` for kept scripts).
- `tools/sign-off.sh` (host helper; never overwrites a file).
- `compose.yaml` mounts, Dockerfile package, README section, `tests/test_signoff.py`, a new step in `tests/box-invariants.sh`.
- Rollback: revert the slice 3 commit. Kept scripts then can't run at all, which fails closed.

## Outcome (updated later)

- To be filled in after slice 3 has run on main.
