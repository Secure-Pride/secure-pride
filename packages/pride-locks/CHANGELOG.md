# Changelog

Every change to pride-locks that someone using it would notice is written here, newest first.

## How versions work

pride-locks uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html). A version has three numbers, MAJOR.MINOR.PATCH, for example 0.1.0.

| Change | Example | Number that goes up |
| --- | --- | --- |
| Something that worked before stops working, or works differently | A lock setting in `compose.yaml` changes, a command is renamed, the sign-off format changes | MAJOR |
| Something new that leaves everything else as it was | A new script, a new command, a new check | MINOR |
| A fix that changes nothing you rely on | A bug fix, a security update, clearer docs | PATCH |

While the first number is 0, the project is young: a MINOR change may still break something, and this file will say so in plain words.

Each change goes under **Unreleased** in the pull request that makes it. A release moves those lines under the new version. `tools/version-check.sh` checks in CI that the README and this file agree.

## [Unreleased]

### Added

- This changelog, and a CI check that the version in the README has a section here.
- "How pride-locks is built" in the README: the three things every change aims for.
- `tools/start.sh`: one command on Mac or Linux that checks the signature of the ready-made box, downloads it by the fingerprint it checked, and runs the lock checks. It works once 0.1.0 is published.

## [0.1.0]

The first version, built in five slices. Not yet released: the signed box image is published once the release tag is pushed.

### Added

- **The box** (slice 1): runs one job with no network, no admin rights and read-only system files, and refuses to run if any of that isn't true.
- **`phish-check`** (slice 1): lists the warning signs of phishing in saved emails, in plain language.
- **The review step** (slice 1): tests a script, checks it has no network code and no secrets, runs it twice to prove it gives the same result, and writes a review sheet.
- **Agent mode** (slice 2): an AI agent writes draft scripts in its own locked box. A gatekeeper holds the API key, allows one address and stops the job at set limits.
- **Signed sign-offs** (slice 3): a script the agent wrote runs only after a person signs for its exact files with their SSH key. A signed revoke stops it again.
- **Redaction** (slice 3b): keys, tokens and card numbers are replaced with markers before anything goes to the AI provider.
- **A published, signed box image** (slice 4): `ghcr.io/secure-pride/pride-locks`, for amd64 and arm64, signed with cosign, with an SBOM and build provenance. The agent image is never published.

### Security

- The image build applies Debian's current security updates on top of the pinned base image.
