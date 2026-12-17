# DECISION-023: pride-locks slice 4, a published and signed box image

**Status**: Accepted. Lands with pride-locks slice 4.
**Date**: 2026-12-17
**Category**: Security | Infrastructure
**Decision ID**: DECISION-023
**Authority**: Charter Tier 2 (an infrastructure and deployment change: document, then act). It carries out slice 4 of [DECISION-018](DECISION-018.md). The founder approved publishing the box image as version 0.1.0 on 2026-12-17 ("Publish it"), after being told that a published image can't be fully taken back.

## Context

Today an organization has to build the box itself with `docker compose build`. That needs the source, a working Docker build and trust in every step of it. Slice 4 in DECISION-018 promised "a published, signed image (GHCR, cosign, SBOM)" so a small organization can pull a ready-made box and check that Secure Pride built it.

Two limits were set earlier and still hold:

- The agent image contains Claude Code, which is © Anthropic. It is never published ([DECISION-019](DECISION-019.md)). Agent mode keeps building locally.
- The site's own release workflow fires on tags shaped `vX.Y.Z`. A pride-locks release must not trigger it.

## Options considered

**Option A: A separate release workflow, run by a `pride-locks-vX.Y.Z` tag, that tests, scans, builds, pushes and signs only the box image.** Chosen.
- Pros: the tag can't match the site's workflow; every release reruns the same checks as CI before anything is pushed; keyless signing ties the image to this repository's workflow, with no signing key to store or leak; the per-run token is the only credential.
- Cons: a second workflow to keep in step with `pride-locks.yml`.

**Option B: Add a push step to the existing `pride-locks.yml`.**
- Cons: that workflow runs on every pull request and on a weekly schedule. A push step there is one wrong condition away from publishing an untested image. Keeping CI unable to push is simpler to reason about.

**Option C: Sign with a long-lived cosign key kept as a repository secret.**
- Cons: a key that can be stolen, rotated and lost. Keyless signing records the signature in the public Sigstore log, and anyone can check it against the workflow's identity.

## Decision

Option A, in `.github/workflows/pride-locks-release.yml`:

- **What is published:** `ghcr.io/secure-pride/pride-locks`, built from the Dockerfile's `lock` target only, for `linux/amd64` and `linux/arm64`. Tags `0.1.0` and `0.1`. No `latest` tag, so nobody gets a new version without choosing it.
- **When:** only on a pushed tag `pride-locks-vX.Y.Z` whose commit is already on `main`, and only if the README states that same version.
- **Checks before push, all blocking:** the host unit tests, a build of the box, `tests/box-invariants.sh`, a guard that the image holds no Claude Code and no agent files, and a Trivy scan for fixable critical and high vulnerabilities.
- **Proof that comes with it:** a cosign keyless signature on the image digest, an SBOM and build provenance (`mode=max`) attached by BuildKit, and a `cosign verify` run by the workflow itself as a last check.
- **Dry run:** a pull request that changes the release workflow runs every step except log-in, push and signing.
- **Permissions:** `contents: read` at the top; the one job adds `packages: write` and `id-token: write`. No other secret is used.

## Rationale

- **Alignment with Secure Pride values:** an organization with no security engineer can get a locked box with one `docker pull` and check its origin with one command. Nothing about the box's behavior changes; it still runs with no network.
- **Trade-offs accepted:** the Trivy scan covers the amd64 image only, since that is the one the runner can load; the arm64 image is built from the same pinned base and files. Two workflows run the same tests. The image build applies Debian's current security updates on top of the pinned base, so two builds of the same source a month apart can differ in those packages; the published image is fixed once pushed, and its SBOM lists exactly what is in it.
- **Risks mitigated:** publishing the agent image by mistake (separate target and a guard), publishing from a branch (the main check), publishing a version the README doesn't describe (the version check), and an image nobody can trace (the signature, SBOM and provenance).
- **Success criteria:** `cosign verify` succeeds against the published tag with the identity written in the README, the package is public, and the image has no `/opt/pride-locks/bin/claude`.

## What this does not protect

- A signature proves which workflow built the image. It does not prove the code is free of bugs.
- Anyone who can push a tag to `main` of this repository can publish a release. Tag protection is a repository setting outside this change.
- The image is only as current as its last build. The weekly CI scan warns about new vulnerabilities, but a published version is not rebuilt by itself; a fix ships as a new version.

## Data flows

One new outbound flow, from GitHub Actions only: the image goes to GitHub's container registry, and the signature's certificate and log entry go to Sigstore's public Fulcio and Rekor services. The log entry names this repository, the workflow and the tag. No user data is involved; the image holds only the code in this folder.

## Implementation plan

1. `.github/workflows/pride-locks-release.yml`, dry-run on its own pull request.
2. README: how to pull the image, check its signature and point `compose.yaml` at it with `PRIDE_LOCKS_IMAGE`.
3. Merge, then push tag `pride-locks-v0.1.0` on the merge commit.
4. After the run: confirm the package is public, `cosign verify` passes, and the image has no Claude Code.

## Rollback

A published image can't be fully taken back, because people may already have pulled it. If a release is broken or unsafe, publish a fixed version and add a warning to the README and to this record. Deleting a version or making the package private is possible on GitHub, but it destroys a record and needs the founder's word first. The workflow itself can be reverted like any other file; it does nothing until a matching tag is pushed.

## Outcome (updated later)

- To fill in after the first release run.
