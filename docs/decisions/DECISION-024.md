# DECISION-024: A research section on securepride.org, with every draft kept

**Status**: Proposed. Lands with the pull request that adds it. Merging publishes the first paper on securepride.org.
**Date**: 2026-12-24
**Category**: UX | Content | Brand
**Decision ID**: DECISION-024
**Authority**: Charter Tier 2 (a UX change and a new public route: document, then act). Made on the founder's direction of 2026-12-24 about the Full Duplex white paper: "this should be committed to secure pride and published on the website in a distributable form, preserving the working history". Publishing it is the founder's call; the pull request waits for his yes before merge.
**Decision maker**: Claude (autonomous), at the founder's direction

## Context

The Full Duplex white paper was drafted on 2026-12-11 (0.1.0) and edited on
2026-12-14 (0.2.0). Both drafts lived only outside the repository. The site
had no place for long documents: every route is a short page with its own
copy in `src/pages/`.

The founder asked for three things:

1. The paper committed to Secure Pride.
2. The paper on the website in a form people can pass on.
3. The working history kept.

## Decision

- **The Markdown file is the paper of record.** Papers live in
  `docs/research/<slug>/`, one file per version (`v0.1.0.md`, `v0.2.0.md`,
  `v0.3.0.md`). A new version is a new file; earlier files are never edited.
  Each version is committed on its own, with the author date it was finished,
  so the git history reads as the paper's history.
- **The site renders the newest version without retyping it.** The page
  imports the Markdown file and takes Astro's HTML for it. `src/lib/research/dress-paper.ts`
  dresses that HTML for the site: the site's `table.matrix`, the evidence grade labels from the
  security page, citations linked to references. It changes no words. It runs
  on HTML that Astro rendered from a committed file, never on visitor input.
  (A rehype plugin was tried first; Astro 7's default Markdown processor does
  not run rehype plugins without an extra package, so the page does it.)
- **One list of papers.** `src/lib/research/papers.ts` names each paper, its
  versions and its PDF. The build fails if the list and the Markdown front
  matter disagree on the version.
- **A PDF to pass on.** `scripts/research/build_paper_pdf.py` builds a tagged
  PDF (PDF/UA-1) with embedded fonts from the same Markdown file. The PDF is
  committed under `public/research/<slug>/` with no version in its file name,
  so links to it keep working; the version is on its cover and in its
  running head. Rebuild it whenever the paper's version changes.
- **A new secondary route, `/research/`, with the citrine gem.** It sits in
  the footer with Privacy and Security, not in the header, so the header
  does not change. Citrine is already in the shared gem set
  (`--sp-gem-citrine`) and was unassigned. Text uses a 50% mix with charcoal:
  `#815f0e`, 5.03:1 on porcelain and 5.54:1 on glaze (computed from the
  token values with the WCAG formula; not yet measured on the live page).

## Options considered

**A. Markdown of record, rendered by the site, PDF built from the same file.** Chosen.
One source, so the page, the PDF and the repository cannot drift apart.

**B. A hand-built Astro page with the paper's text pasted in.**
Rejected. Two copies of every sentence; the next edit would fix one and miss the other.

**C. Link to the Markdown on GitHub and publish only the PDF.**
Rejected. GitHub is not the organization's front door, and a PDF alone is
hard to read on a phone.

## Consequences

- The paper is public once this merges. Version 0.3.0 calls itself a working
  paper released for comment, not peer reviewed.
- The PDF build needs pandoc and WeasyPrint and fetches fonts from Google
  Fonts at build time. Readers fetch nothing from Google; the fonts are
  embedded. The site build does not run it.
- No licence is stated for the paper. The repository's Apache 2.0 licence
  covers code; choosing a licence for written work is the founder's decision.

## Verification

```bash
npm run check:tokens
npx tsc --noEmit
npm run test        # includes src/lib/research/dress-paper.test.ts
npm run build       # fails if papers.ts and the Markdown disagree on version
python3 -I scripts/research/build_paper_pdf.py \
  docs/research/full-duplex/v0.3.0.md \
  public/research/full-duplex/secure-pride-full-duplex.pdf
```

## Related

- [DECISION-008](DECISION-008.md) and [DECISION-022](DECISION-022.md): the porcelain system this page uses.
- [DECISION-023](DECISION-023.md): the signed box image the paper now grades "Partly in place".
- `docs/research/full-duplex/README.md`: the paper's versions and how to rebuild the PDF.
