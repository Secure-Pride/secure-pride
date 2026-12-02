# DECISION-017: One monorepo in the Secure-Pride organization, separate from its builder

**Status**: Accepted — the founder decided it directly. Recorded after the fact: the change landed on 2026-10-21, and the founder gave the reason on 2026-11-25.
**Date**: 2026-10-21 (decision took effect). Recorded 2026-12-02.
**Category**: Governance | Privacy
**Decision ID**: DECISION-017
**Authority**: Founder decision. This record documents it; it changes no code, setting or deployment.

## Context

Until October 2026, Secure Pride's work was spread across separate repositories whose development the founder describes as "anchored to my personal github". The site lived in `secure-pride`; the Hugging Face profile, `macos-privacy` and the icon set each had their own repository.

On 2026-10-21, [#72](https://github.com/Secure-Pride/secure-pride/pull/72) folded the Hugging Face profile, `macos-privacy` and `aegis-icons` into this repository with their histories, and [`22d0690`](https://github.com/Secure-Pride/secure-pride/commit/22d0690) pointed the links at `Secure-Pride/secure-pride`. Neither recorded why. The [history timeline](../history/secure-pride-timeline.md) listed the reason as its first open question.

## Reason

In the founder's words (2026-11-25):

> as secure pride has developed it has become evident to me that the mission is bigger than any single individual and by continuing to keep the development anchored to my personal github I was not capable of fully isolating it in a way that guarantees personal data isolation and other sensitive boundaries. The monorepo allows SP to be the authority in its own wheelhouse, and is a necessary layer of separation between the organization and its sole builder

Quoted from the founder's message; three typing slips ("peronal", "iolation", "an is") are corrected to "personal", "isolation" and "and is". The words are otherwise unchanged.

## Options considered

The August 2026 consolidation journal ([`docs/journal/PHASE4-STRATEGY.md`](../journal/PHASE4-STRATEGY.md)) weighed three repository structures for a different goal: making four repositories read as one offer to funders.

- **A. Status quo**, four independent repositories, lightly cross-linked.
- **B. Monorepo.** Marked "Not recommended": it would not make a funder read unrelated tools as one offer, and the workspace contract kept projects as separate clones.
- **C. Flagship and satellites**, through README edits only. Recommended.

The October decision answers a question the journal did not ask: where the organization's work lives, and who holds authority over it, apart from the founder's personal account. For that goal, one repository under the `Secure-Pride` organization was chosen. This record does not say the journal was wrong for its own goal.

## Decision

1. Secure Pride's public work lives in one repository, `Secure-Pride/secure-pride`, owned by the organization rather than the founder's personal account.
2. Absorbed repositories keep their full history inside it ([#72](https://github.com/Secure-Pride/secure-pride/pull/72): rewritten into subdirectories, original authors and dates kept, tree hashes matched to each source).
3. Not included, by decision at the time: `secure-pride-design` stays a separate private repository in the organization, and `wireshark-beginner-kit` was held back because its live Pages URL would break.

## Outcome

- Merged 2026-10-21. The site was untouched: `git diff 3acef51 0514cf0 -- . ':!huggingface' ':!packages'` is empty, as #72 also records.
- The move dropped no site tools. Tools left the site earlier, on 2026-04-29 and 2026-10-02 (see the history timeline's Corrections section).

## Open

- Whether `wireshark-beginner-kit` joins the monorepo or stays separate is not decided here.
- The root `decisions/` folder (scanner series, July to August) reuses the numbers 001 to 003. This record continues the `docs/decisions/` series.

## Rollback

Not applicable. This record documents a decision already in effect. Reversing the decision itself would be a new decision record.
