# design.securepride.org: contained design library

**Status**: Contained, usable selectively. Not the main site's design system.
**Contained on**: 2026-12-16 · **Decision**: [DECISION-022](../../../decisions/DECISION-022.md)
**Main site system**: [`docs/brand/design-system.md`](../../design-system.md)

This folder holds the record of the design system that `design.securepride.org`
serves, and of the work done on it since. It does not copy that work into this
public repository. It pins it: every version below names an exact commit or
deployment, so any component can be pulled out of it later, byte for byte.

Nothing here was deleted, renamed or redeployed. The design repository, its
history and the `design.securepride.org` deployment are untouched.

## Where it lives

| Thing | Location | Notes |
|---|---|---|
| Source | `Secure-Pride/secure-pride-design` (private) | Claude Design handoff bundle plus later work. Deployed root is `project/` (`wrangler.toml`). |
| Deployment | Cloudflare Pages project `secure-pride-design`, account "Personal and Nonprofit Projects" | Custom domain `design.securepride.org` (DNS CNAME to `secure-pride-design.pages.dev`, proxied). Direct upload with wrangler, no git integration, so a merge to the design repo deploys nothing. |
| Deployed file manifest | [`deployment-manifest.tsv`](deployment-manifest.tsv) | 82 files, read from the Cloudflare API on 2026-12-16. |
| Verifier | [`tools/verify_pages_deployment.py`](tools/verify_pages_deployment.py) | Checks, file by file, which git revision a deployed file matches. Read-only. |
| Pinned token snapshot | [`../../upstream/colors_and_type.css`](../../upstream/colors_and_type.css) | The deployed `colors_and_type.css`, retrieved 2026-10-02, SHA-256 in `snapshot.json`. Still guarded by `npm run check:tokens`. |

## Versions

Archive labels, assigned 2026-12-16 so the states can be told apart. Semantic
versioning: a renamed or revalued token is a breaking (major) change.

| Label | What it is | Pin | Deployed? |
|---|---|---|---|
| **v1.0.0** "Kintsugi V1, as served" | The Claude Design handoff (2026-04-22) as deployed | Pages deployment `e5fb8118` (2026-04-30T01:33Z), built from commit `8d4ff94` with uncommitted changes | **Yes. This is what `design.securepride.org` serves today.** |
| **v2.0.0** "Kintsugi V2" | Neon-to-gem migration and the component factory (Phases 0–1, 2026-07-31 to 2026-09-11) | commit `9309f6e` | No |
| **v2.1.0** "Imari editorial" | A new `project/index.html` design-language homepage (2026-12-12, footer fix 2026-12-14) | commit `b8d6df1` (design repo `main`) | No |

### v1.0.0 exists partly outside git

`verify_pages_deployment.py` against the deployment manifest (run 2026-12-16):

- **76 of 82** deployed files are byte-identical to commit `8d4ff94`.
- **2 differ** from that commit: `/README.md`, `/preview/brand-logos.html`.
- **4 exist in no commit**: `/index.html`, `/iterm/README.md`,
  `/iterm/secure-pride.itermcolors`, `/preview/colors-gems.html`.

So six files of the live design site have no copy in git. The deployment
reported `commit_dirty: true`. The only known copies are the Cloudflare
deployment and, possibly, the working tree it was uploaded from. Cloudflare
keeps old Pages deployments, but deleting the Pages project would delete them.
Recovering those six files into the design repo is the open preservation step.

## Components you can pull

Paths are in `Secure-Pride/secure-pride-design`. Pick the version, then the file.

| Component | v1.0.0 path (deployed) | v2.x path | Depends on |
|---|---|---|---|
| Token sheet (color, type, radius, motion, glow) | `project/colors_and_type.css` | same path, revalued | Self-hosted Orbitron, Rajdhani, Inter, JetBrains Mono under `project/fonts/` |
| Editorial layer | `project/editorial.css` | same | `colors_and_type.css` |
| Preview pages (colors, type, spacing, buttons, badges, cards, hero, motifs, logos, favicon system) | `project/preview/*.html` | changed in v2; the factory builds them from `factory/components/*.html` + `factory/manifest.json` | `colors_and_type.css` |
| Component factory and its raw-hex guard | not deployed | `factory/build.mjs`, `factory/components/`, `factory/partials/` | Node; v2 tokens |
| Identity kit (rounded shield, scaled, mono, social, usage rules) | `project/identity-kit/` | same | none. The rounded shield is retired as the mark ([DECISION-010](../../../decisions/DECISION-010.md)); usable as artwork. |
| Favicon set | `project/favicons/` | changed in v2 | none |
| Web UI kit prototype | `project/ui_kits/web/` | changed in v2 | `colors_and_type.css` |
| React design-system viewer | `project/design-system-v2.jsx` | changed in v2 (mirrored at `docs/brand/design-system-v2.jsx`) | its own token copy |
| Imari editorial homepage | v1 `index.html` is a different page, not in git | `project/index.html` (v2.1.0) | inline styles, inline images |
| iTerm color scheme | `/iterm/` in the deployment only | not in git | none |

## Token names that collide with the main site

The main site and v2.x use the same names for different brass values. A v2
component pasted into the main site picks up the main site's values for these
names, and a v2 token sheet loaded on the main site would change live colors.

| Token | Main site and v1.0.0 | v2.x |
|---|---|---|
| `--sp-brass-highlight` | `#f5d07a` | `#ffe8b8` |
| `--sp-brass-light` | `#e2b25b` | `#f5d07a` |
| `--sp-brass-mid` | `#8a5f1e` | `#e2b25b` |
| `--sp-brass-dark` | `#4a341a` | `#6a4a1c` |

The worst case, measured: the main site's gold page text on porcelain is
`--sp-brass-mid`. At `#8a5f1e` it measures 4.81:1 (passes AA). Under the v2
value `#e2b25b` it would measure 1.67:1 (fails AA).

v2.x also adds tokens the main site does not declare: `--sp-cell-bg`,
`--sp-frosted`, `--sp-rule-text`, `--sp-steel`. The four `--glow-*` values
are softer in v1.0.0 than in the main site's `tokens.css`; no stylesheet the
main site serves references a `--glow-*` token (checked 2026-12-16).

## How to pull a component

1. Choose the version and record its pin (deployment id or commit).
2. Copy the one file you need, not the token sheet.
3. Rename every v2 brass reference to a main-site role from
   `src/styles/site-tokens.css` (`--gold-1`, `--gold-2`, `--gold-3`,
   `--gem-on-light`), or to a prefixed local name. Never load a second
   `colors_and_type.css` on the main site.
4. Replace Orbitron with a main-site face. The main site loads Shippori Mincho
   B1, Rajdhani, Inter and JetBrains Mono, and nothing else renders.
5. Run `npm run check`, then measure contrast in the browser on porcelain and
   on charcoal.
6. File a decision record naming the component, its pin and what changed.

## Not changed, and why

- **The live design site.** Still serving v1.0.0. Whether it stays up, frozen,
  or is redeployed from v2.1.0 is the founder's call (DECISION-022, open item 1).
- **Web analytics on the design site.** The Pages project has a Cloudflare Web
  Analytics tag in its build config. The main site's guardrails exclude
  analytics. Left as found; flagged in DECISION-022.
- **The design repo.** No files changed there. Its README still opens with
  instructions for coding agents to implement its designs; DECISION-022
  overrides that for the main site.
