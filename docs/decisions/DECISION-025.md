# DECISION-025: The Document Engine comes back on the porcelain shell, linked from /tools

**Status**: Proposed. Lands with the pull request that adds it.
**Date**: 2026-12-27
**Category**: UX | Brand | Content
**Decision ID**: DECISION-025
**Authority**: Charter Tier 2 (a UX change and a newly linked public route: document, then act). Made on the founder's direction of 2026-12-27 on the tool-restoration task: "bring the highest value over after a thorough review improvement and translation to the new design".
**Decision maker**: Claude (autonomous), at the founder's direction

## Context

The 2026-11-25 tool inventory (summarised in `docs/history/secure-pride-timeline.md`)
listed five restore candidates. Each was re-read in full on 2026-12-27 before
choosing:

| Candidate | What exists | Fit for securepride.org |
|---|---|---|
| Document Engine | Working React tool at `/tools/document-engine/` since #14 (2026-05-09); never linked | **Chosen.** Working code, runs entirely in the browser, no data leaves the tab |
| Certificate audit | `mazze93/cert-audit-renewal`: a private zsh tool that audits one person's macOS keychains against their own step-ca | Not a public web tool. Publishing it is the founder's call, and it would need a different shape (a guide) to help an organization |
| Smart Form Filler | `mazze93/smart-form-filler` v4: a Tampermonkey userscript | **Not fit.** It matches every site (`@match *://*/*`), keeps profile data unencrypted in userscript storage, writes profile names into the page with `innerHTML`, and registers fill tools on `unsafeWindow.mcpBridge`, which any page can define. A privacy-first organization should not point people at it until those are fixed |
| Audit Toolkit page | Marketing copy removed 2026-04-29 (`f9169df`) describing a three-layer audit that was never built | Highest mission value as an idea, but it is a new tool to build and verify, not a restoration |
| Floor Up reader | No source found | Nothing to restore |

The Document Engine still rendered the retired identity: teal, purple, cyan
and pink inline styles, Rajdhani headings, the old shield-padlock, and the
tagline "Where we draw the line online", which no page on the site uses now.
It had its own full-screen layout instead of the page shell.

Review findings in the old component (kept at
`docs/brand/archive/document-engine-v1/`):

1. The text inputs and text areas set `outline: none`, so keyboard focus on them was invisible.
2. Switching templates replaced every field with that template's defaults,
   discarding what had been typed, with no warning.
3. Printed text ran 7 to 10.5 CSS px (about 5 to 8 pt); the footer was 7.5 px.
4. The pink "DON'T" label at 7 px sat on a pale pink tint at 3.13:1.
5. Every document's footer claimed "CC BY 4.0". DECISION-024 records that
   no licence has been chosen for Secure Pride's written work.
6. In Edit view the preview was unmounted, so printing from Edit printed nothing.

## Decision

- **The tool moves onto `PageShell`**, like the scanner (DECISION-014): porcelain
  page, Tools route and its sapphire gem, a charcoal boundary plate, `k-label`,
  `k-button` and the site focus ring. Styles live in `src/styles/site-document.css`.
- **The printed sheet uses the porcelain system**: Shippori Mincho B1 titles,
  Inter body, Rajdhani labels, JetBrains Mono code, the heart-lock mark of
  DECISION-010 (copied from `BrandMark.astro` into `DocumentMark.tsx`, because
  the Astro component cannot render inside React), a gold seam under the title,
  and garnet and emerald (mixed with charcoal) for the do / don't pair.
- **Fixes for the six findings**: the site focus ring; one shared field set
  (title, subtitle, lead, body, footer) so switching templates relabels fields
  and keeps text; print sizes from 11 to 30 px; do / don't text at 5.09:1 and
  5.25:1 on their tints; an editable footer line that defaults to
  "© {year} Secure Pride" with no licence; the preview stays mounted and is
  hidden on screen only.
- **The parser is pure and tested** (`markdown.ts`, `markdown.test.ts`). Every
  string still renders as a React text node; there is no `innerHTML`.
- **The boundary is said on the page and on /tools**: nothing is saved or sent,
  closing the tab discards the draft, and documents carry Secure Pride's name
  and mark but are Secure Pride documents only when Secure Pride issues them.
- **Linked** from a new section on `/tools/` and from the footer's tool list.

## Options considered

**A. Link the old component as it was.** Rejected: it would have put the
retired identity, an invisible focus ring and an unchosen licence on a
linked page.

**B. Rebuild on the porcelain shell and link it.** Chosen.

**C. Rebuild but leave it unlinked.** Rejected: the founder asked for the
tool to be brought over, and an unlinked page helps nobody find it.

## Consequences

- Anyone can make a page that carries Secure Pride's name and mark. That was
  already true of the unlinked route; linking it makes it easier to find. The
  page states that such documents are Secure Pride's only when Secure Pride
  issues them. Removing the link reverts this exposure in one line each in
  `src/pages/tools.astro` and `src/lib/site/nav.ts`.
- The colours on the sheet were computed with the WCAG formula from token
  values, not measured on the live page. `site-document.css` records each pair.
- The form filler findings are recorded here, not fixed: that repository is
  outside this one.

## Verification

```bash
npm run check:tokens
npx tsc --noEmit
npm run test        # includes src/components/tools/document-engine/markdown.test.ts
npm run build
```

Then open `/tools/document-engine/`, type in each field, switch templates
(text stays), choose Edit and press Save as PDF: only the sheet prints.

## Related

- [DECISION-008](DECISION-008.md), [DECISION-014](DECISION-014.md), [DECISION-022](DECISION-022.md): the porcelain system and the scanner's use of it.
- [DECISION-010](DECISION-010.md): the heart-lock mark.
- [DECISION-024](DECISION-024.md): no licence chosen yet for written work.
