# DECISION-022: The main design system is what securepride.org renders; design.securepride.org is contained

**Status**: Proposed. Lands with the PR that adds it; documentation only.
**Date**: 2026-12-16
**Category**: UX | Brand | Architecture
**Decision ID**: DECISION-022
**Authority**: Charter Tier 2 (a UX and design-system decision: document, then act). Made on the founder's direction of 2026-12-15: "First order is preserve dont overwrite. Hard work was done on that design system it should not be wantonly written over, but it should be contained so that we can use its design components selectively, while the main design system should reflect what is currently deployed on the main site." Nothing here changes the live site, the design repository or the design deployment.
**Decision maker**: Claude (autonomous), at the founder's direction

## Context

Two design systems carry the Secure Pride name, and the repository pointed at
both as the source of truth.

- **The main site.** securepride.org is served by the Worker `secure-pride`.
  On 2026-12-16 its three page stylesheets were byte-identical to a build of
  `main` at `8023c92`. It renders the kintsugi porcelain system of
  [DECISION-008](DECISION-008.md) and [DECISION-014](DECISION-014.md).
- **The design library.** design.securepride.org is the Cloudflare Pages project
  `secure-pride-design`, last deployed 2026-04-30 (deployment `e5fb8118`) from
  `Secure-Pride/secure-pride-design` commit `8d4ff94` with uncommitted changes.
  The design repository has since moved on twice, and neither move was deployed:
  Kintsugi V2 (`9309f6e`, 2026-09-11) and the Imari editorial homepage
  (`b8d6df1`, 2026-12-14).

What the repository said about authority:

| Where | What it said |
|---|---|
| `src/styles/tokens.css`, `docs/brand/README.md` | Shared values are pinned to a 2026-10-02 snapshot of the **deployed** design site (v1) |
| `docs/brand/design-system-v2.jsx` | The **design repository** (v2) is the source of truth |
| `src/styles/site-tokens.css`, `kintsugi-direction.md` | Charcoal must be proposed **upstream** to design.securepride.org before it is shared |
| `docs/brand/README.md`, "Public-site alignment (October 2026)" | The homepage uses Rajdhani headings |

The live site follows none of the upstream claims as a source. It renders its
own composition layer over the pinned v1 values, with Shippori Mincho B1
headings, not Rajdhani.

## Measured divergence (2026-12-16)

| # | Point | Main site (live) | Design library | Consequence |
|---|---|---|---|---|
| 1 | Brass role names | `--sp-brass-light` `#e2b25b`, `-mid` `#8a5f1e`, `-highlight` `#f5d07a`, `-dark` `#4a341a` | v2 renames: light `#f5d07a`, mid `#e2b25b`, highlight `#ffe8b8`, dark `#6a4a1c` | Gold text on porcelain uses `--sp-brass-mid`: 4.81:1 now, 1.67:1 under v2. Importing v2 tokens by name breaks AA on the home page. |
| 2 | Display face | Shippori Mincho B1 800 for page titles, section `h2` and card titles; headings inside `.k-prose` and `.tile` (`h3`) are Inter 600 | Orbitron display, Rajdhani headings | Orbitron is declared in the main bundle and never loads. |
| 3 | Ground | Charcoal `#1a191d` and porcelain `#f0ede8` | v1: indigo-void dark-first (`--sp-bg` `#0a0a1a`); v2.1 homepage proposes `--sp-charcoal` | The design library is catching up to the main site, not leading it. |
| 4 | Glow | No served stylesheet references `--glow-*` | v1 glows softer (10 px / 0.22) than main `tokens.css` (20 px / 0.4) | Harmless today; a pulled component with glow would render brighter than it did on the design site. |
| 5 | Tokens | 69 `--sp-*` declared, 33 referenced by served CSS | v2 adds `--sp-cell-bg`, `--sp-frosted`, `--sp-rule-text`, `--sp-steel` | A v2 component using those renders with missing values. |
| 6 | Reproducibility | Live CSS reproducible from `main` | 6 of the 82 deployed files exist in no commit (`/index.html`, `/iterm/README.md`, `/iterm/secure-pride.itermcolors`, `/preview/colors-gems.html`) or differ from it (`/README.md`, `/preview/brand-logos.html`) | Those six files survive only in the Pages deployment. |
| 7 | Analytics | None (CLAUDE.md guardrail) | Pages project build config carries a Cloudflare Web Analytics tag | Not changed here. |

Method: rendered values from headless Chromium via Cloudflare Browser
Rendering, script at `docs/brand/tools/measure-live-styles.js`; byte comparison
of served CSS against a local build; Pages manifest read from the Cloudflare
API and matched to git with `docs/brand/archive/design-securepride-org/tools/verify_pages_deployment.py`.
design.securepride.org itself could not be fetched from this session, so the
deployed design files were compared by hash, not by rendering.

## Options considered

**A. Make the design repository the source and re-derive the main site from it.**
Rejected. It overwrites the live site with values it does not render (point 1
breaks contrast), and the founder asked for the opposite direction.

**B. Copy the design repository into this public repository as an archive.**
Rejected for now. The design repository is private and holds unreleased work
and uploaded images (about 35 MB). Copying it publishes it. A pointer with
exact pins preserves as much and publishes nothing new.

**C. Document the main system from the rendered site, and contain the design
library in place with pins, a manifest and a pull procedure.** Chosen.

## Decision

1. **The main design system is what securepride.org renders.** Its record is
   `docs/brand/design-system.md` v1.0.0, measured 2026-12-16. When the record,
   the source and the live site disagree, measure the live site.
2. **design.securepride.org is a contained library, not an upstream.** Its
   record is `docs/brand/archive/design-securepride-org/`: where it lives,
   archive versions v1.0.0 (deployed), v2.0.0 (Kintsugi V2), v2.1.0 (Imari
   editorial), the deployed file manifest, the token collisions and a
   six-step procedure for pulling one component.
3. **The pinned token snapshot stays.** `tokens.css` keeps its values and
   `npm run check:tokens` keeps guarding them. The snapshot is now read as a
   pin of the library's v1.0.0, not as an upstream to follow.
4. **Charcoal is the main system's own token.** It no longer waits on an
   upstream proposal.
5. **Nothing is deleted, renamed or redeployed.** Earlier wording in the brand
   docs stays visible, marked as superseded with the date.

## Rationale

- **Preservation**: every state of the library is pinned to a deployment id or
  commit, so any component can be recovered exactly. The six files with no git
  copy are named, so the gap is visible.
- **Accuracy**: the main system's record is measured from the rendered site, so
  it describes what visitors get.
- **Safety**: no CSS rule changes. The PR's built `dist/` is compared with
  `main`'s file by file; see Validation.
- **Privacy**: no new requests, storage or third parties on the public site.
  The measurement ran against public pages only.

## Implementation

- `docs/brand/design-system.md` (new): measured main system v1.0.0.
- `docs/brand/tools/measure-live-styles.js` (new): the read-only measurement.
- `docs/brand/archive/design-securepride-org/` (new): `README.md`,
  `deployment-manifest.tsv`, `tools/verify_pages_deployment.py`.
- `docs/brand/README.md`, `docs/brand/kintsugi-direction.md`,
  `docs/brand/design-system-v2.jsx`: dated notes only. Earlier text kept.
- No file under `src/` changes. The comments in `tokens.css` and
  `site-tokens.css` that call the library an upstream are left for a later
  build PR, so this one cannot change the built site.

## Validation

- `npm run check` passes (token guards, Astro build, `tsc --noEmit`).
- `dist/` built from this branch (`d7083dc`) and from `main` (`8023c92`) at the
  same path: all 179 files byte-identical (SHA-256). Built at different paths,
  three tool pages differ only in Astro's `astro-island uid`, which follows the
  build path, not the source.
- `npm test`: 23 files, 215 tests pass.
- The measurement script re-run against all nine public routes reproduced the
  gem and type values in `design-system.md`.
- `verify_pages_deployment.py` reproduces the 76 / 2 / 4 split for `8d4ff94`.

## Open items for the founder

1. **design.securepride.org's future.** It serves v1.0.0, which neither
   repository's `main` matches. Keep it frozen as the library's public face,
   redeploy it from v2.1.0, or retire it. Recommended: keep it frozen until the
   six deployment-only files are back in git.
2. **Recover the six deployment-only files** into the design repository, from
   the working tree they were uploaded from or from the live site.
3. **Web Analytics tag** on the Pages project, against the analytics guardrail.
4. **Orbitron** `@font-face` rules in `global.css`: unused; removing them is a
   build change and needs its own small PR.

## Rollback

Revert the PR. No data, storage, deployment or external service is involved.

## Outcome (updated later)

- Pending review.
