# Full Duplex

**AI uplift on the floor, for attackers and for the organizations they target.**
A white paper by Mazze LeCzzare, founder of Secure Pride. Drafted with Claude
at the author's direction.

## Versions

Every version is kept as it was written. Read them in order to see what
changed; Appendix C of each version lists every sentence whose meaning
changed, with the old wording struck through.

| Version | Date | File | What it is |
|---|---|---|---|
| 0.3.0 | 2026-12-24 | [v0.3.0.md](v0.3.0.md) | Working paper released for comment on securepride.org. pride-locks facts re-checked at `3056e11`. This is the version on the site and in the PDF. |
| 0.2.0 | 2026-12-14 | [v0.2.0.md](v0.2.0.md) | Strict editorial pass to white paper conventions. |
| 0.1.0 | 2026-12-11 | [v0.1.0.md](v0.1.0.md) | First draft. |

0.1.0 and 0.2.0 were first saved as
`2026-12-11_full-duplex-uplift-whitepaper_v0.1.0.md` and
`2026-12-14_full-duplex-uplift-whitepaper_v0.2.0.md`, and are committed here
byte for byte. Their front matter still describes them as unpublished drafts,
which they were.

## Where it is published

- Web: <https://securepride.org/research/full-duplex/>
- PDF: <https://securepride.org/research/full-duplex/secure-pride-full-duplex.pdf>

## Rebuilding the PDF

The PDF is built from the newest Markdown file and committed. Rebuild it
whenever a new version is added:

```bash
python3 -m pip install weasyprint   # once; pandoc must be installed too
python3 -I scripts/research/build_paper_pdf.py \
  docs/research/full-duplex/v0.3.0.md \
  public/research/full-duplex/secure-pride-full-duplex.pdf
```
