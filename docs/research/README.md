# Research

Working papers from Secure Pride. Each paper has its own folder, one Markdown
file per version. A new version is a new file; earlier files are never
edited, so the folder and the git history together show how each argument
changed. See [DECISION-024](../decisions/DECISION-024.md).

| Paper | Newest version | On the site | PDF |
|---|---|---|---|
| [Full Duplex](full-duplex/) | 0.3.0, working paper (2026-12-24) | `/research/full-duplex/` | `/research/full-duplex/secure-pride-full-duplex.pdf` |

To add a paper: make `docs/research/<slug>/v0.1.0.md`, add it to
`src/lib/research/papers.ts`, add a page under `src/pages/research/`, and
build its PDF with `scripts/research/build_paper_pdf.py`.
