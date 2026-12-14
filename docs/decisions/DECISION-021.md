# DECISION-021: pride-locks slice 3b, redaction in the gatekeeper

**Status**: Accepted. Lands with pride-locks slice 3b.
**Date**: 2026-12-09
**Category**: Security | Privacy
**Decision ID**: DECISION-021
**Authority**: Charter Tier 2 (a security decision on a data flow to a third party: document, then act). It carries out the redaction part of slice 3 in [DECISION-018](DECISION-018.md), split off as slice 3b in [DECISION-020](DECISION-020.md), on the founder's direction of 2026-12-09 to ship each slice as soon as the last one lands. It adds protection and weakens none, so it does not need Tier 3 approval.

## Context

In agent mode, everything the agent reads can end up in a request to the AI provider. The agent reads the task, its drafts and any sample files the person gives it. A real email pasted in as a sample can carry an API key, a reset token or a card number. Slice 2's gatekeeper holds the model key and counts requests, but it passes each request body through untouched. Once a secret is in a request, it has left the organisation.

## Options considered

**Option A: Redact known patterns in the gatekeeper, replace each match with a marker, fail closed.** Chosen.
- Pros: the gatekeeper is already the one way out, so every request passes it; the agent can't turn it off; replacing a match with `[redacted:<group>]` keeps the request usable, so the agent can still finish the job; counts go in the journal and the values go nowhere.
- Cons: pattern matching only finds what it has a pattern for; replacing text inside a request could in principle break the request.

**Option B: Refuse any request that contains a secret.**
- Pros: simplest; nothing secret leaves.
- Cons: one secret in a sample file stops the whole job, and the person may not know why. An agent would also learn to work around a refusal rather than a marker.

**Option C: Redact inside the agent's box before it reads files.**
- Cons: a hijacked agent controls its own box, so a filter there can be switched off. The gatekeeper runs in a separate box the agent can't reach.

## Decision

Option A, in `gatekeeper/redact.py` (standard library only):

- **Groups.** `credentials` (the same seven patterns the review uses to refuse a script, plus whole private-key blocks), `card-numbers` (13 to 19 digits starting 2 to 6 that pass the Luhn check) and `email-addresses`. The policy's new `[redaction]` section chooses them. `credentials` is required. The shipped policy turns on `credentials` and `card-numbers`. `email-addresses` is off by default, because a useful script such as a phishing checker has to see the addresses in an email.
- **Decoded, not raw.** A JSON body is parsed and every string in it, object keys included, is redacted after decoding, then the body is written out again. Matching the raw text missed a key right after an escaped newline (`\nAKIA...`), because the escape hides the word boundary; a test now covers it. A body with nothing to take out is passed on byte for byte.
- **Fail closed.** A body that isn't UTF-8 text can't be checked, so it isn't sent, and that is journalled as `redaction_refused`.
- **Journal counts, never values.** `requests.jsonl` gains a `redacted` field with counts by group, and `breaks.jsonl` gets a `redacted` entry. Tests check that neither the key nor a redacted value is ever written.
- **No drift.** A test fails if the gatekeeper's credential list and the review's list stop matching.

## Rationale

- **Alignment with Secure Pride values:** less leaves the organisation by default, and the protection sits where a hijacked agent can't reach it.
- **Trade-offs accepted:** some false matches (a long number that happens to pass the Luhn check) are replaced in the request. The agent sees a marker, not an error, so the cost is small.
- **Risks mitigated:** a key, token or card number in a sample file reaching the AI provider.
- **Success criteria:** in CI, a fake key sent through the real gatekeeper arrives at the stand-in model as a marker, and neither journal contains it.

## What this does not protect

Said plainly in the README too:

- It can't find a secret it has no pattern for, such as a password written as an ordinary word.
- It can't recognise sensitive facts written in plain language: health, gender, sexual orientation, immigration status, where someone lives. **Sexual orientation and gender identity data must stay out of the inbox and the agent's files.** Pattern redaction is not a safeguard for it.
- A secret deliberately disguised (split up, encoded or spelled out) passes through. The agent is treated as possibly hijacked, so redaction is a seatbelt for honest mistakes, not a wall against a determined agent. The wall is still that the agent never holds the model key and can only reach one address.
- Phone numbers are not covered yet; their formats vary too much to match without many false hits.

## Data flows

No new flow. The same request bodies go to the same one host. What changes is what is in them, and that the journal gains counts.

## Implementation plan

1. `gatekeeper/redact.py` with unit tests (`tests/test_redact.py`).
2. The gatekeeper calls it on every body before forwarding; policy schema gains `[redaction] groups`; the image copies the new file.
3. `tests/agent-invariants.sh` step 5 sends a fake key through the real gatekeeper in Docker and checks the model got a marker and the journal holds no value.
4. README: what is redacted, what isn't, and how to change the groups.

## Rollback

Revert the PR. A policy file with a `[redaction]` section then fails the old gatekeeper's strict schema check, so it refuses to start rather than run unchecked. Remove the section from the policy after reverting.

## Outcome (updated later)

- To fill in after the first real agent runs.
