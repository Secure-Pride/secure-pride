# DECISION-018: pride-locks, a locked box for one job, ships in slices inside the monorepo

**Status**: Accepted. Slice 1 lands with this record.
**Date**: 2026-12-09
**Category**: Security | Architecture | Infrastructure
**Decision ID**: DECISION-018
**Authority**: Charter Tier 2 (new infrastructure and security design: document, then act). The founder set the direction on 2026-12-09: build the roadmap packages rather than rewrite the roadmap, call the container pride-locks, and "ship one vertical slice MVP that builds on foundations which already exist and as soon as that lands ship the next one on the new foundation".

## Context

The README roadmap lists "Reproducible, auditable container templates" as planned. The goal is a package an under-resourced organization can run without a security engineer or a frontier AI model.

The founder's description of the container (2026-12-09): agents in "security first sandboxes" that "write deterministic scripted code", whose "primary byproduct is reusable useful scripts tools artifacts that actually help organizations day today and defend them from threats".

The main threat is a hijacked agent: it reads untrusted material (a phishing email, a web page) that tells it to leak data or keys, or to write a script that looks useful but does harm later.

Foundations that already existed:

- The site image pipeline: two-stage build, non-root runtime, a blocking Trivy scan before anything is pushed, GHCR publishing with the per-run `GITHUB_TOKEN` (`.github/workflows/release.yml`).
- `mazze93/secure-container-template`: `python:3.15-slim`, non-root uid 10001, SBOM and provenance attestations, cosign signing.

## Options considered

**A. Build the full design at once** (agent, gatekeeper, signed review, policy tiers).
- Pros: one release with the whole idea.
- Cons: nothing usable until all of it works; the riskiest parts (agent, keys) would land with the least-tested base.

**B. Ship in vertical slices, each usable on its own.** Chosen.
- Pros: each slice is small enough to test fully; slice 1 is useful with no AI at all; later slices build on a box already proven in CI.
- Cons: slice 1 has no agent yet, so it doesn't yet show the full idea.

**C. A separate repository.**
- Cons: DECISION-017 puts Secure Pride's public work in one repository. Organizations run the image and one compose file; they don't fork it, so a template repository adds nothing.

## Decision

pride-locks lives in `packages/pride-locks` and ships in slices.

**Slice 1 (this change):**

- **The box.** `compose.yaml` runs one job with no network (`network_mode: none`), a read-only root filesystem, all capabilities dropped, `no-new-privileges`, Docker's default seccomp filter, a non-root user, and memory, CPU and process limits. `/inbox` is read-only, `/outbox` is the only writable path that survives, `/work` is in-memory scratch.
- **Fail closed.** The controller (`lock/run.py`) checks all of the above from inside the container and refuses to run or review a job if any check fails. `tests/box-invariants.sh` proves this in CI: the locked box passes, and the same image started without the lock settings, or as root, refuses.
- **The review step.** `review SCRIPT` parses the code, refuses networking imports in a script that declares `"network": false`, scans for credential patterns, runs the script's tests, runs the script twice on its sample inputs and requires identical output, and writes a review sheet with SHA-256 fingerprints and a checklist a person completes.
- **One useful script.** `phish-check` reads saved emails and reports phishing warning signs (sender check failures, display-name spoofing, reply-to mismatch, link text that differs from its target, links to bare IP addresses or punycode names). No network, no third-party packages, deterministic output.
- **CI** (`.github/workflows/pride-locks.yml`): controller and script tests, shellcheck, image build, box invariants, and a blocking Trivy scan. It never pushes an image.
- The base image is pinned by digest; Dependabot proposes updates.

**Later slices (not in this change):**

2. An agent inside the box, with a small gatekeeper container as the only way out: one allowed host (the model provider), the API key held only by the gatekeeper, and hard per-job limits that stop the run and record why. The limits reuse the `Breaker` from the kintsugi module in `mazze93/ollama-vault-rag` (MIT), lifted whole with its tests and licence notice.
3. Stronger review: a signed sign-off on each kept script (`ssh-keygen -Y sign`/`verify`), tiers for what a script may touch, and redaction of what goes to the model provider. Design ideas from `mazze93/praxis-aegis`.
4. A published, signed image (GHCR, cosign, SBOM). Tags `pride-locks-v*` so the site's release workflow doesn't fire. Publishing needs the founder's yes.

## Rationale

- **Alignment with Secure Pride values**: no telemetry; nothing leaves the box; the organization keeps its files on its own machine; the guide is written for people without a security background.
- **Trade-offs accepted**: slice 1 has no agent. It still delivers a working defensive tool and the review path every later script goes through.
- **Risks mitigated**: a container started without its lock settings refuses to run jobs; a script with network code, a planted key, failing tests or non-repeatable output fails review.
- **Success criteria**: the pride-locks workflow passes on main; an organization can follow the README from a clean machine to a phishing report.

## Deployment and rollback

- Merging to `main` redeploys securepride.org through Workers Builds. This change touches no site source: `git diff --stat main -- . ':!packages/pride-locks' ':!docs/decisions/DECISION-018.md' ':!.github/workflows/pride-locks.yml' ':!.github/dependabot.yml'` is empty, and `npm run check` passes.
- Rollback: revert the merge commit. No image is published, no data is stored, and no setting outside this package changes.

## Outcome (updated later)

- To be filled in after slice 1 has run on main and after slice 2.
