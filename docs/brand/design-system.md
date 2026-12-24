# Secure Pride main design system, v1.0.0 (as deployed)

**Status**: Canonical for securepride.org. Decision: [DECISION-022](../decisions/DECISION-022.md).
**Measured**: 2026-12-16, live securepride.org, headless Chromium (Cloudflare Browser Rendering), 1280 × 900.
**Source it matches**: `Secure-Pride/secure-pride` `main` at `8023c92`. The three stylesheets the live
pages load (`global.DBm_oR5S.css`, `RunningHead.3L5EZwU3.css`, `index.DNPvCznX.css`) are byte-identical
to a local `npm run build` of that commit (SHA-256 compared).
**Design intent and rules**: [`kintsugi-direction.md`](kintsugi-direction.md). This file records what renders;
that file records why.

## Authority

The main system is what securepride.org renders. When this file, the source and
the live site disagree, measure the live site, then fix whichever is wrong in a
reviewed change. The design library at `design.securepride.org` is contained in
[`archive/design-securepride-org/`](archive/design-securepride-org/README.md)
and is a parts bin, not an upstream.

Layers, in order:

1. `src/styles/tokens.css`: shared `--sp-*` values, still pinned to the 2026-10-02
   snapshot of the deployed `colors_and_type.css` (`npm run check:tokens`).
2. `src/styles/site-tokens.css`: the composition roles below. Pages use these.
3. Page and component styles (`site*.css`, `vessel.css`).

## Surfaces

| Role | Token | Value | Where it renders |
|---|---|---|---|
| Charcoal (sumi) | `--charcoal` | `#1a191d` | `body`, header, home `main` (`.surface-charcoal`) |
| Charcoal deep | `--charcoal-deep` | `#121214` (mix 70% charcoal + black) | footer |
| Charcoal line | `--charcoal-line` | `#454346` | rules on charcoal |
| Porcelain | `--porcelain` | `#f0ede8` | every inner page `main` (`.surface-porcelain`) |
| Porcelain glaze | `--porcelain-glaze` | `#faf8f5` | raised tiles |
| Porcelain line | `--porcelain-line` | `#d4cfc7`; cell rules render `#b8b6b3` | rules on porcelain |

## Ink

Contrast measured from the rendered colors.

| Role | Value | On porcelain | On charcoal |
|---|---|---|---|
| `--ink` | `#1a191d` | 15.0:1 | n/a |
| `--ink-soft` (table cells) | `#49484a` | 7.82:1 | n/a |
| `--ink-muted` (running head, small labels) | `#6b6a6a` | 4.63:1 | n/a |
| `--porcelain` (text on charcoal) | `#f0ede8` | n/a | 15.0:1 |
| `--porcelain-dim` (nav, footer text) | `#c5c3bf` | n/a | 9.92:1 |
| `--sp-text-primary` (the `body` default) | `#eeeef6` | n/a | 15.15:1 |

## Accents

| Role | Value | Rule |
|---|---|---|
| `--indigo` | `#2a1f54` | Links and emphasis on porcelain, 12.64:1 |
| `--indigo-on-dark` | `#d0d0f5` | On charcoal, 11.68:1 |
| `--opal` | `#ff5f1f` | Button fill under charcoal text (5.75:1). Never text on porcelain (2.60:1) |
| `--opal-on-light` | `#a3431e` | Opal as text on porcelain, 5.31:1 |
| `--gold-1/2/3` | `#b48438`, `#e2b25b`, `#f5d07a` | The seam only |

## One gem per route

`data-gem` on the page root. Raw `--gem` is for rules and shapes; text uses the
`-on-light` or `-on-dark` variant. Each value measured on its route.

| Route | Gem | `--gem` | on-light (porcelain) | on-dark (charcoal) |
|---|---|---|---|---|
| `/` | gold | `#e2b25b` | `#8a5f1e` 4.81:1 | `#e2b25b` 8.96:1 |
| `/threat-model/` | amber | `#e8871a` | `#8b561b` 5.24:1 | `#e8871a` 6.59:1 |
| `/tools/`, `/tools/scanner/` | sapphire | `#0fb5c9` | `#156773` 5.59:1 | `#0fb5c9` 7.06:1 |
| `/stakes/` | garnet | `#c8321e` | `#b7301e` 5.23:1 | `#d46a5b` 5.01:1 |
| `/founder/` | tourmaline | `#c81e6c` | `#b71d64` 5.34:1 | `#d66697` 5.19:1 |
| `/contact/` | emerald | `#10c96a` | `#157144` 5.17:1 | `#10c96a` 7.98:1 |
| `/privacy/` | amethyst | `#8b2ecc` | `#822cbe` 5.88:1 | `#ae71d6` 5.11:1 |
| `/security/` | lapis | `#3a6ad9` | `#3660c2` 4.96:1 | `#678bdd` 5.25:1 |
| `/research/` | citrine | `#e8a500` | `#815f0e` 5.03:1 (computed, DECISION-024) | `#e8a500` 8.17:1 (computed) |

The home page's fact-cell labels render amber (`#e8871a`) on charcoal, not gold.

## Type

Four faces load on every measured route: Shippori Mincho B1, Rajdhani, Inter,
JetBrains Mono. Nothing else loads.

| Voice | Face | Rendered (desktop) |
|---|---|---|
| Statement: home `h1` | Shippori Mincho B1 800 | 78.08 px, line 81.98 px, tracking −1.56 px |
| Statement: page `h1` | Shippori Mincho B1 800 | 64 px, line 69.12 px, tracking −0.96 px |
| Section `h2` | Shippori Mincho B1 800 | 34.56 px, line 39.74 px |
| Card title `h3` | Shippori Mincho B1 800 | 19.2 px |
| Prose and tile heading (`.k-prose h3`, `.tile h3`) | Inter 600 | 1.2rem, line 1.35, no tracking (from `site-content.css`; not in the nine-route measurement) |
| Route word (outlined) | Rajdhani 700, uppercase | 160 px, transparent fill, 1.25 px stroke in the page gem |
| Navigation | Rajdhani 600, uppercase | 14.72 px, tracking 1.47 px |
| Labels, table heads | Rajdhani 600, uppercase | 12.48 px, tracking 2.0 px, in `--gem-on-light` |
| Reading | Inter 400 | 16 px, line 26 px |
| Record: running head | JetBrains Mono 500, uppercase | 11.52 px, tracking 0.69 px |
| Record: evidence grade | JetBrains Mono 600, uppercase | 11.52 px, tracking 0.92 px |

Orbitron is still declared in `global.css` (`@font-face` 400, 700, 900), but no
rule uses it and no route loads it. It is dead weight, kept until a reviewed
cleanup removes it.

## Components

| Component | Class | Rendered |
|---|---|---|
| Primary button | `.k-button--opal` | opal fill, charcoal text, Rajdhani 600 15.68 px uppercase, tracking 1.57 px, radius 2 px, padding 0 22 px |
| Ghost button, dark ground | `.k-button--ghost-dark` | porcelain text, 1 px `--porcelain-dim` border, same type and radius |
| Ghost button, light ground | `.k-button--ghost-light` | charcoal text, 1 px charcoal border |
| Ruled cell | `.cell`, `.cell__label` | hairline bottom rule, label in the interface voice |
| Comparison table | `table.matrix` (`--compact`, `--limits`) | Rajdhani heads in the page gem, Inter cells in `--ink-soft`, porcelain-line rules |
| Evidence grade | `.grade` (`--verified` and others) | square-cornered label, radius 2 px, 1 px border, the grade is always a word |
| Running head and folio | `.running-head` | JetBrains Mono, hairline under it |
| Doorway | `.doorway` | home links, hairline under each |
| Gold seam | SVG under each page head | brass tokens, never animated |
| Vessel | `.vessel__statement` | the mendable home statement ([DECISION-008](../decisions/DECISION-008.md)) |
| Footer | `.site-footer` | charcoal deep, porcelain-dim text, charcoal-line top rule |

Layout: content `.wrap` max width 1240 px.

## Token inventory

`tokens.css` declares 69 `--sp-*` tokens. The stylesheets the live pages load
reference 33 of them. The other 36 (the spacing scale `--sp-1` to `--sp-20`,
most legacy neon aliases, the opal cream/core/deep steps, the deeper brass steps
and others) are declared and pinned but unused by the public pages. Keep them
pinned: removing one is a change to the shared contract and needs its own
decision.

## Re-measuring

- **In a browser**: [`tools/measure-live-styles.js`](tools/measure-live-styles.js), a read-only
  Playwright function. It was run on 2026-12-16 against all nine routes above and
  reproduced every gem and type value in this file.
- **Without a browser**: build `main`, then compare the `_astro/*.css` names and
  SHA-256 with the stylesheets `https://securepride.org/` links. Identical bytes
  mean the source and the live site agree.
