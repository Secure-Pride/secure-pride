---
title: "pride-locks — design handoff"
version: 1.1.0
date: 2026-12-18
status: ready for the designer
audience: the designer building Secure Pride's official design pages (an AI assistant or a person)
source: Secure-Pride/secure-pride at 7681204 (pride-locks slices 1 to 4)
owner: Secure Pride (founder approves all public copy)
tags: [pride-locks, design-handoff, brand, tools, accessibility, kintsugi]
---

# pride-locks — design handoff

This handoff covers two things you design. Read section 0 first. Everything else is reference you can return to.

- **Part A** is a public page, `securepride.org/tools/pride-locks/`, that tells pride-locks' story and gets someone from "what is this?" to a first run.
- **Part B** is a blueprint for the interface people use while pride-locks runs. Nothing in Part B is built yet. It sets the shapes and words so the page and any future tool agree.

## 0. How to use this handoff

1. **Build Part A first.** It is the flagship. Part B exists so the screenshots and drawings on Part A match what people will later see.
2. **Use only the facts in section 2.** Each one is in the code today. If you want a claim that isn't there, write it in your notes as a question for the founder and leave it out of the page.
3. **Use the site's own design parts (section 5).** Don't invent new colors, fonts or components. If you need something new, name it and say why.
4. **Every page must meet WCAG 2.1 AA (section 7).** Accessibility is part of the design from the first draft.
5. **When you're unsure, ask.** Send your questions back with your draft, one per line.

## 1. The story

### The problem in one person's day

A small queer-serving nonprofit has one person who handles "the computer stuff" on top of their real job. A message arrives that looks like it's from the bank. A donor's spreadsheet needs cleaning before it goes to a grant report. There's no security engineer to call, and no money for one.

AI agents could help. They can write a small program for almost any chore in minutes. But an agent that can read your files and reach the internet is also the risk this person was hired to avoid. For groups whose members face harassment for who they are, one leaked list is a real danger.

### What pride-locks does about it

pride-locks puts the work in a locked box.

- **The box has no internet.** A job reads the files you put in one folder and writes results to another. It can't reach anything else on your computer.
- **The agent works in its own locked box.** Its only way out is a gatekeeper. The gatekeeper talks to one address, the AI provider's. It holds your AI key so the agent never sees it. It takes keys, tokens and card numbers out of what the agent sends. It stops everything when a job goes over a set limit, and writes down why.
- **What the agent makes is a plain script.** A review checks the script for tests, network code and hidden passwords. It runs the script twice to prove it gives the same answer both times, then writes a sheet a person can read.
- **A person signs for it.** The script runs only after a person signs for its exact files with their own key. If one byte changes, it stops until someone looks again. A signed revoke stops it for good, and the record of both stays.
- **The script is what you keep.** The agent leaves. The script stays, runs offline, and can be shared with the next organization that has the same chore.

### Why "pride-locks"

A lock that is yours. Pride for the people it protects. The name also carries the brand's central idea, kintsugi, through what happens at a limit.

The Secure Pride site is built on kintsugi, the craft of mending broken pottery with gold so the break stays visible. pride-locks makes the same choice in software. When a limit stops a job, the stop is written down in plain words. The site calls that "the break is the record". Nothing is hidden or quietly retried.

### The one line

Use this as the page's main heading unless the founder picks another:

> **Let the agent work. Keep the key.**

Other lines to offer the founder, each true today:

- "An AI writes the tool. A person signs for it. The tool stays."
- "Locked boxes for useful work."
- "Every stop is written down."

## 2. Facts you may use (as of 7681204)

Grade each claim on the page with the site's existing grade words. The grade is the word, shown in a square label. Color only repeats it.

| Claim | Grade | Where it lives |
| --- | --- | --- |
| A job runs with no network, read-only system files, no admin powers, and limits on memory, CPU and processes. | In the repository | `packages/pride-locks/compose.yaml` |
| The box checks its own lock settings and refuses to run if any check fails. | In the repository | `lock/run.py` (`check-box`) |
| `phish-check` reads saved emails (`.eml`) and gives each one of three results: *likely phishing*, *suspicious*, *no warning signs found*. | In the repository | `scripts/phish-check` |
| The review tests a script, checks for network code and secrets, runs it twice for the same result, and fingerprints every file (SHA-256). | In the repository | `lock/run.py` (`review`) |
| An agent (Claude Code) writes scripts in its own box. It can see only `task` and `drafts`. | In the repository | `compose.yaml`, `agent/` |
| The gatekeeper holds the AI key, allows one address, and stops at set limits, writing the reason to `journal/breaks.jsonl`. | In the repository | `gatekeeper/` |
| The gatekeeper takes API keys, tokens, private keys and card numbers out of each request. Email addresses are optional. | In the repository | `gatekeeper/redact.py`, DECISION-021 |
| A kept script runs only with a valid SSH-signed sign-off for its exact files. A signed revoke wins. | In the repository | `lock/signoff.py`, DECISION-020 |
| Organizations can download a ready-made, signed box image. | Not yet in place | Slice 4: the release workflow is merged (`.github/workflows/pride-locks-release.yml`, DECISION-023), but no `pride-locks-v0.1.0` release has run yet. Change this row to *In the repository* only after `cosign verify` passes against the published tag. |
| Tiers for what a script may touch beyond its own folders. | Not yet in place | Planned after slice 3b |

**Things the page must never claim:** that pride-locks makes an organization "secure", any count of users, scans or threats, any certification, or that redaction catches everything.

**Limits the page must state plainly** (copy them from the package README, not from memory):

- A phishing report lists warning signs. It can't prove a message is safe.
- Anything in `task`, and whatever the agent writes, can reach the AI provider. Use made-up examples there.
- Redaction finds things that look like keys or card numbers. It can't spot private facts in plain words.
- The agent image contains Claude Code, which isn't Secure Pride's to share. It is built on your computer and never published.

## 3. Who reads the page

| Reader | What they need first | What would make them leave |
| --- | --- | --- |
| **The one-person IT team** at a small nonprofit | "Can I run this without a security engineer?" Then the three commands. | Jargon, a wall of text, no clear first step |
| **A volunteer or contractor with technical skills** | What's locked and how to check it. Where the code is. | Claims without a way to check them |
| **A funder, partner or journalist** | Why it matters, in one screen. Proof that it's real. | Hype, invented numbers, a sales funnel |

Design for the first reader. The other two get what they need from the grades and the "Inspect it" section.

## 4. Part A: the public page

**Route:** `/tools/pride-locks/`. It sits under Tools, so it uses the Tools gem, **sapphire** (`data-gem="sapphire"`, set by the route). Don't add a new gem: all eight are assigned.

**Shell:** `PageShell` with `eyebrow`, `heading` and `lede`, the same as `/tools/scanner/`. One gold seam under the page head (`PageShell` draws it). No second seam elsewhere in the view.

### Section order

Each section is one idea. Readers should never need to jump back up the page.

1. **Page head**
   - Eyebrow: `Agent sandbox · Runs on your computer`
   - Heading: the one line from section 1.
   - Lede (draft): "pride-locks runs AI-written tools in locked boxes on your own computer. A person signs for each tool before it runs. Every stop is written down."
2. **What you get today.** A `ledger ledger--two` block. Left cell: the four parts (box, `phish-check`, review, agent mode) as a short list. Right cell, labelled *Before you use it*: the four limits from section 2. Primary action: `k-button k-button--opal`, text "Set it up in four steps", linking to the setup section on this page.
3. **How it works: the five rooms.** The signature drawing (see "The signature drawing" below). Under it, the same five steps as an ordered list, which is what screen readers, phones and print get.
4. **Set it up.** The four setup steps from the package README, each with its command in a code block that has a Copy button. Show the expected result of the box check ("Every line should say `PASS`") as a small terminal-style record in JetBrains Mono.
5. **Your first job: check emails for phishing.** Three steps and one example result line for each of the three results. Use made-up emails only.
6. **When the agent writes a tool.** The keep-and-sign path in five steps: describe, draft, review, sign, run. Show the review sheet's PASS and FAIL rows and the `list` result (*may run*, *won't run: not signed*, *changed*, *revoked*).
7. **Every stop is written down.** A charcoal plate (`surface-charcoal`, like `SecurityPlate`) that shows one example break from the journal as a record line, beside a sentence: "When a job reaches a limit, everything stops and the reason is written down. Read it before you raise a limit. It usually caught something real." Use a made-up entry with the real field names (`ts`, `kind`, `detail`).
8. **What it can't do.** The limits as a table with the grade words, the same pattern as the scanner's "What the scanner catches and misses" table.
9. **Inspect it. Run it. Know the boundary.** Links to the package README, the decision records (DECISION-018 to DECISION-021, and DECISION-023) and the test scripts.
10. **What comes next.** Slice 4 and tiers, graded *Not yet in place*. No dates.

### The signature drawing: five rooms

Draw pride-locks as rooms joined by one gold seam, in the site's yobitsugi style: shards from different vessels joined by one mend.

```mermaid
flowchart LR
  T[task folder] --> A[agent box]
  A -->|only way out| G[gatekeeper]
  G -->|one address, key added, secrets taken out| P[AI provider]
  A --> D[drafts]
  D --> R[review box]
  R --> S[person signs]
  S --> K[kept scripts]
  I[inbox] --> L[lock box: no internet]
  K --> L
  L --> O[outbox]
```

- Each room is a porcelain tile with a charcoal outline and a `Rajdhani` label.
- The gold seam runs only along the paths that carry a person's decision: review, sign, keep. Gold means "a person mended this". Don't use gold on any other path.
- The gatekeeper is the one room drawn in fire opal (iron-red lacquer). It is where wet lacquer sits before it cures, which fits a checkpoint.
- **Interaction (optional):** stepping through the list (keyboard Tab or a "Next step" button) highlights one room at a time and shows its one-sentence caption. No hover-only content.
- **Reduced motion:** with `prefers-reduced-motion`, highlights change instantly. No animation is required to understand the drawing.
- **No JavaScript:** the drawing renders complete with every room labelled. The ordered list next to it carries all the meaning.
- The drawing is `aria-hidden="true"` because the list says everything it says.

### Update to `/tools/`

Add a third `ledger ledger--two` block after the scanner and Wi-Fi blocks, following their pattern:

- Label: `Available · Runs on your computer`
- Title: `pride-locks`
- Two sentences of description and one opal button: "See how it works".
- Right cell, *Before you use it*: needs Docker; no internet once built; agent mode is optional and needs an AI key.

### Social card

One new card for this page, made the same way as `public/og/securepride-og.png` (see `docs/brand/art/build-og.mjs`): the one line, the mark, the seam. No screenshots of terminals in the card; they don't read at small sizes.

## 5. Design parts to use

Everything below exists in the site today. Use these names.

**Tokens** (`src/styles/site-tokens.css`, which references `tokens.css`):

| Role | Token | Rule |
| --- | --- | --- |
| Reading surface | `--porcelain`, `--porcelain-glaze` | Default page ground |
| Dark band | `--charcoal` | Plates, header, footer |
| Text | `--ink`, `--ink-soft`, `--ink-muted` | On porcelain only |
| Links | `--indigo` | On porcelain |
| Primary action | `--opal` | Fills buttons under charcoal text. Never text on porcelain (2.6:1 fails). |
| The mend | `--gold-1` to `--gold-3` | The seam only |
| Page gem | `--gem`, `--gem-on-light`, `--gem-on-dark` | Raw `--gem` for rules and shapes; the `-on-` versions for text |

**Type:**

| Voice | Face | Use |
| --- | --- | --- |
| Statement | Shippori Mincho B1 800 | The page heading only |
| Interface | Rajdhani 600, uppercase, tracked | Labels, buttons, room names |
| Reading | Inter 400/500 | Body text |
| Record | JetBrains Mono | Commands, file paths, journal lines, PASS/FAIL |

**Components and classes:** `PageShell`, `GoldSeam`, `SecurityPlate` (as the pattern for the charcoal plate), `ledger`, `ledger--two`, `cell`, `cell__label`, `k-prose`, `k-button k-button--opal`, `k-link`, `matrix matrix--compact` for tables, and the evidence grade labels.

**Motion:** `--ease-settle`, `--dur-lacquer` (260 ms), `--dur-cure` (900 ms). Motion only where it carries meaning. Nothing else animates.

## 6. Part B: blueprint for pride-locks in use

Today pride-locks runs from a terminal and writes plain files. A future "lock board" would be a local, offline viewer for those files. This part fixes its shapes and words now, so the public page's drawings and any later tool agree.

**Hard rules for any lock board:**

- It runs on the same computer and makes **no network calls**. No fonts, scripts or images from other sites.
- It **reads** files. The only things it may write are a review checklist tick and an unsigned statement. Signing happens with the person's own key, outside the board.
- It never shows a key, token or secret value, even if one is somewhere it can read.
- It never decides for the person. A FAIL is shown as a FAIL, with the reason, and with no button to override it.

### Data the board reads

| Object | File | Fields to show |
| --- | --- | --- |
| Box check | output of `check-box` | Each check's name, PASS or FAIL, and the reason |
| Script | `scripts/NAME/manifest.json`, `kept/NAME/` | Name, version, what it claims to do |
| Review sheet | `reviews/NAME.md` (`outbox/review/NAME.md` for built-in scripts) | Each automatic check with PASS or FAIL, the person's checklist, file fingerprints |
| Sign-off statement | `reviews/NAME.sign-off.json`, `sign-offs/*.json` | `decision` (keep or revoke), `script`, `version`, `tree_sha256`, `reviewed`, the signer from `allowed_signers` |
| Run verdict | output of `list` | *may run* or *won't run* with the reason: *not signed*, *changed* or *revoked* |
| Break | `journal/breaks.jsonl` | `ts`, `kind` (for example `breaker`, `redacted`, `refused_path`, `redaction_refused`), `detail` |
| Request | `journal/requests.jsonl` | `ts`, `path`, `bytes_in`, `bytes_out`, `status`, `redacted` counts. Never content. |
| Limits | `gatekeeper/policy.toml` | Each limit with its plain comment |
| Job result | `outbox/NAME/` | The report, as written |

### Screens

Each screen has one job. Each lists its states, because the empty and failed states are where people get lost.

1. **Is the box locked?** Runs or shows the box check. States: all PASS (one calm line); any FAIL (stop, the failing line first, the fix from the README's troubleshooting list). Never show a FAIL in green or a PASS in red; the word leads.
2. **Run a job.** Pick a script from the *may run* list, see what it will read (`inbox`) and where results go (`outbox`). States: nothing in `inbox` ("Put the files to check in the inbox folder"); running; done with a link to the report; refused with the reason.
3. **Read a report.** Shows `phish-check`'s report with its three results as words, with the warning that it can't prove a message is safe.
4. **Review a draft.** The review sheet as a checklist. Automatic checks are read-only. The person's checklist can be ticked. States: a check failed (signing is not offered); all passed (shows the statement to sign and the exact command to sign it).
5. **Kept scripts.** Every script with its verdict and the signer's name. A revoked script stays in the list, marked revoked, with both records. Nothing disappears.
6. **The journal.** Breaks first, newest first, in plain words ("Stopped: too many calls to the AI provider in one run"), then requests as counts. Redaction shows as "2 credentials taken out", never the values.
7. **Agent run** (only if agent mode is set up). The task text, the gatekeeper's limits, and a live count of calls against the limit. When it stops, the break is the first thing on screen.

### Words the board uses

Use these exact words so the page, the README and the board match: *box*, *locked*, *inbox*, *outbox*, *task*, *drafts*, *review*, *sign-off*, *keep*, *revoke*, *kept scripts*, *gatekeeper*, *limit*, *break*, *journal*, *taken out*. Don't use "sandbox escape", "zero trust", "military-grade" or "AI-powered".

## 7. Accessibility (WCAG 2.1 AA is the floor)

- Real elements: `<main>`, `<nav>`, `<button>`, `<label for>`, `<ol>` for steps. No `div` buttons.
- Contrast: 4.5:1 for normal text, 3:1 for large text. Use the contrast notes in `site-tokens.css`. Fire opal is never text on porcelain.
- Every control works with Tab, Enter and Space, with a visible focus ring.
- PASS, FAIL and every grade are written as words. Color and icons only repeat them.
- Code blocks: a real Copy button with an accessible name ("Copy the build command"), and a visible "Copied" message announced with `aria-live="polite"`.
- Plain language: sentences of 8 to 15 words where you can, one idea per paragraph, and every technical word explained the first time it appears (Docker, SSH key, SHA-256).
- Steps are instructions: "Run this", not "You may wish to run this".
- Touch targets at least 44 × 44 CSS px.
- Reading order matches visual order on phones. The five-rooms drawing stacks vertically below 760 px, with a vertical gold rule, like the disclosure timeline.
- Respect `prefers-reduced-motion`.

## 8. Security and privacy rules for the page

- No analytics, tracking, embeds or third-party scripts.
- Fonts are self-hosted. No font or icon CDNs.
- The site's Content Security Policy allows styles only from its own files (`style-src 'self'`). No inline `style` attributes; use classes.
- Example data is made up. No real names, emails, organizations or client stories without the founder's written yes.
- Commands on the page must match the README exactly. A test or a manual check before launch should compare them.

## 9. What not to do

- No glow, rainbow fills, neon, or "hacker" visuals. The site ended that direction on purpose (see `docs/brand/kintsugi-direction.md`).
- Don't animate, glow, rotate or put text on the brand mark.
- No invented numbers, badges, testimonials or assurance language.
- One idea per view. Negative space is part of the design.
- No anchor-jumping long scroll beyond this page's own sections.

## 10. Ideas that would help it get noticed

These are optional. Each one needs the founder's yes before it goes on the page.

1. **A printable "lock card."** One page, the four setup steps and the three phishing results, for the wall next to the office computer. Real print CSS, no app needed.
2. **A recorded first run.** A captioned screenshot sequence of setup to first report, with text alternatives. It shows the process without promising anything a video might imply.
3. **The break gallery.** Journal entries from the test suite, which uses made-up data, each with one line on what it caught. Readers see a stop being recorded.
4. **"What leaves your computer" in one picture.** The task folder and the gatekeeper's one address, and nothing else. This is the question careful readers ask first.
5. **A shared scripts shelf (later).** Once slice 4 ships, a page listing signed scripts other organizations can keep, each with its review sheet. This is the "reusable tools" promise made visible.
6. **Translation.** Ask the founder which language comes first. Plan the layout for longer strings now.

## 11. Before you hand it back

- [ ] Every claim on the page appears in section 2, with its grade.
- [ ] Every command matches `packages/pride-locks/README.md` character for character.
- [ ] Sapphire is the only gem. Gold appears only on the seam and the person's-decision paths.
- [ ] Keyboard-only run-through reaches every control in order, with a visible focus ring.
- [ ] Screen reader run-through: the five-rooms list makes sense without the drawing.
- [ ] Contrast checked for every text and background pair.
- [ ] Works without JavaScript and with reduced motion.
- [ ] No network requests to any other site (check the browser's network panel).
- [ ] Questions for the founder are listed, one per line.

## Sources

- `packages/pride-locks/README.md`: how it works, setup, limits
- `docs/decisions/DECISION-018.md` to `DECISION-021.md`: slice order, agent and gatekeeper, signed sign-off, redaction
- `docs/decisions/DECISION-023.md`: the published, signed box image (slice 4)
- `docs/decisions/DECISION-022.md`: the live site's design system is the source of truth, not design.securepride.org
- `docs/brand/kintsugi-direction.md` and `DECISION-008`: the site's design direction
- `src/styles/site-tokens.css`: tokens and contrast notes
- `src/pages/tools.astro`, `src/pages/tools/scanner.astro`: the tool page pattern to follow
