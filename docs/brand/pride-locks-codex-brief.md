---
title: "pride-locks page — build brief for Codex"
version: 1.0.0
date: 2026-12-18
status: ready to hand to Codex
audience: an AI coding agent (OpenAI Codex) with this repository checked out and no other context
source: Secure-Pride/secure-pride at 7681204
spec: docs/brand/pride-locks-design-handoff.md (v1.1.0)
owner: Secure Pride (founder approves all public copy)
---

# pride-locks page — build brief for Codex

This brief turns the design handoff into one bounded coding task. The handoff is the spec. This file says what to build from it, in what order, what not to touch, and how to prove it's done.

## Paste this into Codex

> Build Part A of `docs/brand/pride-locks-design-handoff.md`: a new page at `/tools/pride-locks/` and a pride-locks entry on `/tools/`. Follow `docs/brand/pride-locks-codex-brief.md` exactly. Read both files in full before you write code. Use only the facts in section 2 of the handoff. Reuse the site's existing components and tokens. Don't add dependencies. Finish when every item under "Done means" passes. Open one pull request, and list your questions for the founder in its description, one per line.

## 1. Read first, in this order

1. `docs/brand/pride-locks-design-handoff.md`: the whole spec. Sections 0, 2, 4, 5, 7, 8, 9 and 11 apply to this task. Section 6 (Part B) is context only.
2. `packages/pride-locks/README.md`: the source of every command and every limit on the page.
3. `src/pages/tools/scanner.astro` and `src/pages/tools.astro`: the pattern to copy.
4. `src/layouts/PageShell.astro` and `src/lib/site/nav.ts`: how a page gets its route, gem and footer link.
5. `src/styles/site-tokens.css`: tokens and the contrast notes.
6. `CLAUDE.md` and `docs/COPILOT-INSTRUCTIONS.md`: the project rules. They govern any AI assistant, not just Claude.

## 2. Scope

**Create:**

| File | What |
| --- | --- |
| `src/pages/tools/pride-locks.astro` | The page, ten sections in the handoff's order (section 4). Use `PageShell` with `route={routeFor('/tools/')}` and `path="/tools/pride-locks/"`, as `scanner.astro` does with its own path, so the canonical URL is the page's own and the sapphire gem and the single gold seam come from the shell. |
| `src/components/site/FiveRooms.astro` | The five-rooms drawing as inline SVG, `aria-hidden="true"`, beside an `<ol>` that carries all its meaning. Stacks vertically below 760 px. Works with no JavaScript. |
| `src/styles/site-pride-locks.css` | Any styles the page needs that the site doesn't already have. Tokens only, no raw colors. |
| `src/lib/site/pride-locks-commands.ts` | Every command shown on the page, as exported constants. The page reads them from here. |
| `src/lib/site/pride-locks-commands.test.ts` | A vitest test that reads `packages/pride-locks/README.md` and fails if any exported command isn't found in it character for character. |

**Change:**

| File | What |
| --- | --- |
| `src/pages/tools.astro` | Add a third `ledger ledger--two` block after the scanner and Wi-Fi blocks, as the handoff's "Update to `/tools/`" describes. |
| `src/lib/site/nav.ts` | Add `{ href: '/tools/pride-locks/', label: 'pride-locks' }` to `TOOL_LINKS`. Update `nav.test.ts` if it pins the list. |

**Reuse:** `PageShell`, `SecurityPlate` (the pattern for the charcoal "Every stop is written down" plate), `ledger`, `cell`, `cell__label`, `k-prose`, `k-button k-button--opal`, `k-link`, `matrix matrix--compact`, and the grade words in `src/lib/site/security-controls.ts` (`GRADE_LABEL`: *In the repository*, *Partly in place*, *Owner's statement*, *Not yet in place*). For code blocks with a Copy button, use `src/components/tools/wifi-enterprise/ui/CommandBlock.tsx` if it fits. If it needs changes, keep them backward compatible with the Wi-Fi guide.

**Out of scope.** Leave these for another pull request:

- Part B, the lock board.
- The social card (`public/og/`). It needs the founder's yes on the heading first.
- Every idea in section 10 of the handoff.
- Anything in `packages/pride-locks/`. The page describes the package. It doesn't change it.
- `docs/brand/upstream/`, `tokens.css` and `design.securepride.org`. DECISION-022 says the live site's styles are the source of truth, and the token guard (`npm run check:tokens`) fails if the upstream snapshot changes.

## 3. Rules that will fail review

- **Facts.** Every claim on the page must come from section 2 of the handoff, shown with its grade word. The signed image row stays *Not yet in place* unless the founder says the release passed `cosign verify`. Never claim "secure", user counts, certifications, or that redaction catches everything.
- **Content Security Policy.** The policy is `style-src 'self'` plus build hashes (see `_headers`). No `style=""` attributes and no inline `<style>` written at runtime. Use classes.
- **No network.** No third-party scripts, fonts, images, embeds, analytics or CDNs. Fonts are already self-hosted through `@fontsource`.
- **No new dependencies.** `package.json` must not change.
- **Colors.** Fire opal (`--opal`) is never text on porcelain. Gold (`--gold-1` to `--gold-3`) appears only on the seam and on the review, sign and keep paths in the drawing. Sapphire is the only gem.
- **Words.** Use the vocabulary in the handoff's "Words the board uses". Never use "sandbox escape", "zero trust", "military-grade" or "AI-powered". No glow, neon or rainbow.
- **Example data.** Made-up only. Journal lines use the real field names `ts`, `kind`, `detail`.

## 4. Done means

Run each one and paste the output into the pull request.

```bash
npm ci
npm run check     # token guard, Astro build, tsc
npm test          # vitest, including the new commands test
```

Then, with `npm run dev`:

- [ ] `/tools/pride-locks/` renders all ten sections, and `/tools/` shows the new block.
- [ ] The footer lists pride-locks under the tools links.
- [ ] Keyboard only: Tab reaches every control in reading order with a visible focus ring. Enter and Space work on every button.
- [ ] Copy buttons have names like "Copy the build command", and "Copied" is announced (`aria-live="polite"`).
- [ ] With JavaScript off, the page is complete and the drawing shows every room labelled.
- [ ] With `prefers-reduced-motion: reduce`, nothing animates.
- [ ] At 375 px wide, the drawing stacks vertically, and reading order matches what's on screen.
- [ ] The browser's network panel shows no requests to other origins.
- [ ] Every text and background pair is at least 4.5:1, or 3:1 for large text. List the pairs you checked in the pull request.
- [ ] The page's canonical link is `https://securepride.org/tools/pride-locks/`, not `/tools/`.

Then serve the built site the way production does. The site is a Worker with static assets, so `npm run dev` doesn't apply `dist/_headers`:

```bash
npm run build && npm run build:worker && npx wrangler dev
```

- [ ] The response for `/tools/pride-locks/` carries the `Content-Security-Policy` header from `dist/_headers`.
- [ ] The page loads with no CSP errors in the browser console.

## 5. What to hand back

One pull request against `main` with:

1. Screenshots of `/tools/pride-locks/` at 1280 px and 375 px.
2. The command output from section 4.
3. **Questions for the founder**, one per line. Expect at least: which heading line to use (section 1 of the handoff offers four), and whether the eyebrow text is right.
4. Anything in the handoff that didn't match the code, with the file and line where you found it.

Don't merge it. The founder approves all public copy.
