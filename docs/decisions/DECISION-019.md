# DECISION-019: pride-locks slice 2, an agent in its own box with a key-holding gatekeeper

**Status**: Accepted. Lands with pride-locks slice 2.
**Date**: 2026-12-09
**Category**: Security | Architecture | Privacy
**Decision ID**: DECISION-019
**Authority**: Charter Tier 2 (authentication, key handling and a third-party AI service: document, then act). It carries out slice 2 of [DECISION-018](DECISION-018.md), on the founder's direction of 2026-12-09 to ship the next slice "on the new foundation" as soon as slice 1 landed.

## Context

Slice 1 gave a box with no network that runs reviewed scripts. Slice 2 adds the part that makes new scripts: an AI agent. An agent needs to reach an AI model, which means a network path and an API key. Both are what an attacker wants.

The main threat is a hijacked agent. It reads something that tells it to send data or the key somewhere, to call other services, or to run up cost. A second threat is a script the agent writes that looks useful but does harm when someone runs it.

## Options considered

**A. Give the agent the key and a filtered internet connection.**
- Pros: simplest.
- Cons: the key sits in the box a hijacked agent controls. A filter on a shared network is easy to get wrong.

**B. Agent with no route out; a separate gatekeeper holds the key and is the only neighbour.** Chosen.
- Pros: the key never enters the agent's box. The agent's network is `internal`, so it has no route to the internet even if the filter were wrong. One small, standard-library program decides what leaves, and it can be read in one sitting.
- Cons: one more container. Only the AI calls the gatekeeper allows will work.

**C. Run a local model, so nothing leaves the computer.**
- Pros: no third party at all.
- Cons: needs hardware most small organizations don't have, and weaker models write weaker scripts. Worth adding later as a second upstream; it fits behind the same gatekeeper.

## Decision

Option B.

- **Gatekeeper** (`packages/pride-locks/gatekeeper/`): a reverse proxy on the agent's private network. It forwards only the paths in `policy.toml` (`/v1/messages`, `/v1/messages/count_tokens`) to one host (`api.anthropic.com`) over TLS 1.3. It drops the agent's own credential and cookie headers and adds the real key, read from a Compose secret file. It refuses to start if the policy has an unknown key or a wrong value, or if the key is missing or is the placeholder.
- **Limits** (kintsugi Breaker, adapted from `mazze93/ollama-vault-rag`, MIT): a cap on calls, on one call's size and on all calls together. A limit stops everything, and the gatekeeper stays stopped until a person restarts it. Every break goes to `journal/breaks.jsonl`. Every forwarded call goes to `journal/requests.jsonl`, with sizes and status only, never content or the key.
- **Agent** (Claude Code, pinned to one version by sha512, fetched at build time): it runs in the same box as slice 1, on an `internal` network. It runs with `--bare`, file tools and `python3` only, `dontAsk` permissions, a turn limit, no saved session, and pride-locks rules appended to its system prompt. Its box mounts `task/` (read-only) and `drafts/` only. It never sees `inbox/` or `outbox/`.
- **Review of drafts**: a separate `review` box with no network reads `drafts/scripts/` read-only, copies the draft into scratch space and reviews the copy. Its `/inbox` is empty, so a draft under review can't read real files.
- **The agent image is never published.** The Claude Code binary is © Anthropic PBC, all rights reserved. Organizations build it on their own machine.

## Data flows

- `task/` and anything the agent writes can be sent to Anthropic. The README says so in plain words and tells people to use made-up examples. **No SOGI data or real personal data should go in `task/`.** Removing private details automatically is slice 3.
- The key goes from `secrets/model_api_key` to the gatekeeper only. It is never logged, and CI checks that the journal and the agent's output don't contain the test key.
- Nothing reaches Secure Pride. There is no telemetry; the agent runs with Claude Code's non-essential traffic, telemetry, error reporting and auto-update turned off, and has no route out to send them anyway.

## Risks and known limits

- **Not yet tested end to end with a real model and a real key.** CI uses a stand-in model with a throwaway certificate and a test key. It proves the wiring: the agent's real command line runs, its call goes through the gatekeeper, the key is swapped, other paths are refused and the limits stop it. A first real run should be watched.
- A script under review in the `review` box can still write into `reviews/`, so it could change another draft's sheet. The fingerprints in each sheet, kept by the person, show this. Signed review sheets in slice 3 close it.
- The agent image is not scanned by Trivy in CI; the box and the gatekeeper images are, and block on fixable CRITICAL or HIGH findings.
- Whatever the agent reads in `task/` can steer it. The box limits what a steered agent can do: no route out, no key, no access to real files, and a review before anything it writes is used.
- The kintsugi limits are per gatekeeper run, not per day. A person who restarts the gatekeeper resets them.

## Deploy and rollback

Nothing here changes the website or the Worker. A merge to `main` redeploys the site with no change in behaviour. To roll back, revert the slice 2 PR; slice 1 keeps working, since its `lock` service and commands are unchanged.

## Success criteria

- CI shows all three test sets passing: host tests, box invariants, agent invariants.
- A first real run, watched by a person, produces a draft that passes `review-new`, with no refused paths in the journal other than ones the run explains.
