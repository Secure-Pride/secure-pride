#!/usr/bin/env python3
"""Build the distributable PDF of a research paper from its Markdown source.

Usage (from the repository root):

    python3 -I scripts/research/build_paper_pdf.py \
        docs/research/full-duplex/v0.3.0.md \
        public/research/full-duplex/secure-pride-full-duplex.pdf

Needs pandoc and WeasyPrint (`python3 -m pip install weasyprint`). Fonts load
from Google Fonts at build time only; the PDF embeds them, so readers fetch
nothing. The site build does not run this script: the PDF is committed, and
DECISION-024 says when to rebuild it (whenever the Markdown version changes).

The Markdown file is the paper of record. This script changes no words: it
drops the title block (the cover renders it from front matter), links
citations to references, marks evidence grades, and lays the paper out in
the Secure Pride porcelain style for print. Colors are the site tokens,
written out because WeasyPrint has no access to the site's CSS.
"""

from __future__ import annotations

import html
import re
import subprocess
import sys
from pathlib import Path

import weasyprint  # type: ignore[import-not-found]

GRADES = {
    "In the repository": "verified",
    "Partly in place": "partial",
    "Owner's statement": "stated",
    "Not yet in place": "gap",
}
REPO = "https://github.com/Secure-Pride/secure-pride"
FONTS = (
    "https://fonts.googleapis.com/css2?family=Inter:ital,wght@0,400;0,500;0,600;0,700;1,400"
    "&family=JetBrains+Mono:wght@400;500&family=Rajdhani:wght@600"
    "&family=Shippori+Mincho+B1:wght@800&display=swap"
)

# Site tokens (src/styles/site-tokens.css), written out for print.
CSS = """
@import url("%(fonts)s");
@page {
  size: Letter; margin: 22mm 20mm 22mm 20mm;
  @top-left { content: "Secure Pride · %(short)s"; font: 600 7.5pt Rajdhani, sans-serif;
              letter-spacing: 0.16em; text-transform: uppercase; color: #6b6a6a; }
  @top-right { content: "%(kind)s %(version)s"; font: 400 7.5pt "JetBrains Mono", monospace; color: #6b6a6a; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 400 7.5pt "JetBrains Mono", monospace; color: #6b6a6a; }
  @bottom-left { content: "securepride.org/research/%(slug)s/"; font: 400 7.5pt "JetBrains Mono", monospace; color: #6b6a6a; }
}
@page cover { margin: 0; @top-left { content: none } @top-right { content: none }
              @bottom-left { content: none } @bottom-right { content: none } }
html { font: 400 10pt/1.6 Inter, sans-serif; color: #1a191d; }
.cover { page: cover; break-after: page; height: 279.4mm; background: #f0ede8;
         padding: 30mm 24mm 22mm; box-sizing: border-box; position: relative; }
.band { position: absolute; top: 0; left: 0; right: 0; height: 14mm; background: #1a191d;
        color: #c5c3bf; font: 600 8pt Rajdhani, sans-serif; letter-spacing: 0.18em;
        text-transform: uppercase; padding: 5mm 24mm 0; box-sizing: border-box; }
.kicker { font: 600 9pt Rajdhani, sans-serif; letter-spacing: 0.18em; text-transform: uppercase;
          color: #815f0e; margin: 18mm 0 6mm; }
.cover h1 { font: 800 44pt/1.05 "Shippori Mincho B1", serif; margin: 0; letter-spacing: -0.01em; }
.cover .subtitle { font: 400 15pt/1.45 Inter, sans-serif; color: #49484a; margin: 6mm 0 0; max-width: 140mm; }
.seam { height: 1.2pt; margin: 12mm 0 10mm; background: linear-gradient(90deg, #8a5f1e, #e2b25b, #f5d07a, #b48438); }
.meta { width: 100%%; border-collapse: collapse; font-size: 9pt; }
.meta th { text-align: left; width: 34mm; font: 600 7.5pt Rajdhani, sans-serif; letter-spacing: 0.16em;
           text-transform: uppercase; color: #815f0e; padding: 2.4mm 0; vertical-align: top;
           border-top: 0.5pt solid #b8b6b3; }
.meta td { padding: 2.4mm 0; color: #49484a; border-top: 0.5pt solid #b8b6b3; }
.cover blockquote { margin: 12mm 0 0; padding-left: 5mm; border-left: 2pt solid #e8a500; }
.cover blockquote p { font: 800 12.5pt/1.5 "Shippori Mincho B1", serif; margin: 0 0 2mm; }
.cover blockquote p + p { font: 400 7.5pt "JetBrains Mono", monospace; color: #6b6a6a; }
.colophon { position: absolute; left: 24mm; right: 24mm; bottom: 18mm; font-size: 7.5pt; color: #6b6a6a; }
.toc { break-after: page; }
.toc h2, main h2 { font: 800 17pt/1.2 "Shippori Mincho B1", serif; margin: 0 0 5mm; }
.toc ol { list-style: none; padding: 0; margin: 0; }
.toc li { border-bottom: 0.5pt solid #d4cfc7; padding: 2mm 0; }
.toc a { color: #1a191d; text-decoration: none; }
.toc a::after { content: leader(".") target-counter(attr(href), page); color: #6b6a6a;
                font: 400 8.5pt "JetBrains Mono", monospace; }
.toc .n { font: 500 8pt "JetBrains Mono", monospace; color: #815f0e; display: inline-block; width: 9mm; }
main h2 { break-before: page; border-top: 2pt solid #e8a500; padding-top: 4mm; }
main h2.keep { break-before: auto; margin-top: 9mm; }
main h3 { font: 600 11pt/1.35 Inter, sans-serif; margin: 6mm 0 2mm; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
main p { margin: 0 0 3mm; }
a { color: #2a1f54; }
code { font: 400 8.5pt "JetBrains Mono", monospace; background: #faf8f5; border: 0.5pt solid #d4cfc7; padding: 0 1pt; }
del { color: #6b6a6a; }
table { width: 100%%; border-collapse: collapse; margin: 2mm 0 5mm; font-size: 8.4pt; line-height: 1.45; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th, td { border: 0.5pt solid #b8b6b3; padding: 1.8mm 2.2mm; vertical-align: top; text-align: left; }
thead th { font: 600 7pt Rajdhani, sans-serif; letter-spacing: 0.14em; text-transform: uppercase;
           color: #815f0e; border-top: 1.6pt solid #e8a500; }
p.caption { margin-top: 4mm; font: 600 7.5pt Rajdhani, sans-serif; letter-spacing: 0.14em; text-transform: uppercase; color: #49484a; }
.grade { display: inline-block; padding: 0.4mm 1.4mm; border: 0.6pt solid currentColor; border-radius: 1pt;
         font: 500 6.8pt "JetBrains Mono", monospace; letter-spacing: 0.06em; text-transform: uppercase; }
.grade.verified { color: #2a1f54; background: #ebe8ea; }
.grade.partial { color: #8a5f1e; }
.grade.stated { color: #6b6a6a; border-style: dashed; }
.grade.gap { color: #8f3a12; border-width: 1.2pt; }
.cite { font: 500 7.5pt "JetBrains Mono", monospace; color: #6b6a6a; }
.cite a { color: #2a1f54; text-decoration: none; }
ol.refs li { font-size: 8.6pt; margin-bottom: 1.6mm; overflow-wrap: anywhere; }
blockquote { margin: 3mm 0; padding-left: 4mm; border-left: 1.5pt solid #e8a500; color: #49484a; }
"""

CITATION = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")


def front_matter(md: str) -> dict[str, str]:
    """Flat key: value pairs from the YAML block. Enough for our fields."""
    block = md.split("---", 2)[1]
    out: dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            out[key.strip()] = value.strip().strip('"')
    return out


def pandoc(md_path: Path) -> str:
    return subprocess.run(
        ["pandoc", str(md_path), "-f", "gfm-raw_html+yaml_metadata_block+pipe_tables+strikeout",
         "-t", "html5", "--wrap=none"],
        check=True, capture_output=True, text=True,
    ).stdout


def link_citations(fragment: str) -> str:
    """Link [n] in text, never inside tags, code or existing links."""
    parts = re.split(r"(<code>.*?</code>|<a [^>]*>.*?</a>|<[^>]+>)", fragment, flags=re.S)
    def cite(m: re.Match[str]) -> str:
        nums = [n.strip() for n in m.group(1).split(",")]
        links = ", ".join(f'<a href="#ref-{n}">{n}</a>' for n in nums)
        return f'<span class="cite">[{links}]</span>'
    return "".join(p if p.startswith("<") else CITATION.sub(cite, p) for p in parts)


def dress(body: str) -> tuple[str, str, list[tuple[str, str]]]:
    """Return (epigraph html, body html, [(id, title)] for the contents)."""
    # Drop the title block: everything before the first blockquote.
    start = body.find("<blockquote>")
    epigraph = ""
    if start >= 0:
        end = body.find("</blockquote>", start) + len("</blockquote>")
        epigraph = body[start:end]
        body = body[end:]
    refs_at = body.find('id="references"')
    head, refs = (body[:refs_at], body[refs_at:]) if refs_at >= 0 else (body, "")
    if refs:
        ol = re.search(r"<ol[^>]*>", refs)
        if ol:
            refs = refs[: ol.start()] + '<ol class="refs">' + refs[ol.end():]
            close = refs.find("</ol>")
            items, rest = refs[:close], refs[close:]
            counter = iter(range(1, 1000))
            items = re.sub(r"<li>", lambda _: f'<li id="ref-{next(counter)}">', items)
            items = re.sub(r'(?<!href=")(https://[^\s<>()]+[^\s<>().,;:])', r'<a href="\1">\1</a>', items)
            refs = items + rest
    body = link_citations(head) + refs
    for word, cls in GRADES.items():
        body = body.replace(f"<td>{html.escape(word, quote=False)}</td>", f'<td><span class="grade {cls}">{word}</span></td>')
    body = re.sub(r"<colgroup>.*?</colgroup>", "", body, flags=re.S)
    body = re.sub(r"<p><strong>(Table \d+\..*?)</strong></p>", r'<p class="caption">\1</p>', body)
    sections = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    # The opening sections are short: let them run on instead of each taking a page.
    for sid in ("key-findings", "what-we-recommend"):
        body = body.replace(f'<h2 id="{sid}">', f'<h2 id="{sid}" class="keep">', 1)
    return epigraph, body, [(i, re.sub(r"<[^>]+>", "", t)) for i, t in sections]


def build(md_path: Path, out_path: Path) -> None:
    md = md_path.read_text(encoding="utf-8")
    fm = front_matter(md)
    slug = md_path.parent.name
    epigraph, body, sections = dress(pandoc(md_path))
    title = "Full Duplex" if slug == "full-duplex" else fm["title"].split(":")[0]
    subtitle = fm["title"].split(":", 1)[1].strip() if ":" in fm["title"] else ""
    kind = "Working paper" if "working paper" in fm.get("status", "").lower() else "Draft"
    toc = "".join(
        f'<li><a href="#{i}"><span class="n">{n:02d}</span>{html.escape(t)}</a></li>'
        for n, (i, t) in enumerate(sections, 1)
    )
    css = CSS % {"fonts": FONTS, "short": title, "kind": kind, "version": fm["version"], "slug": slug}
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{html.escape(fm['title'])}</title>
<meta name="author" content="{html.escape(fm['author'].split(',')[0])}">
<meta name="description" content="{html.escape(subtitle)}">
<meta name="keywords" content="{html.escape(fm.get('tags', '').strip('[]'))}">
<meta name="dcterms.created" content="{fm['date']}">
<style>{css}</style></head><body>
<section class="cover">
  <div class="band">Secure Pride · Research</div>
  <p class="kicker">{kind} · {fm['version']} · {fm['date']}</p>
  <h1>{html.escape(title)}</h1>
  <p class="subtitle">{html.escape(subtitle)}</p>
  <div class="seam"></div>
  <table class="meta">
    <tr><th>Author</th><td>{html.escape(fm['author'])}</td></tr>
    <tr><th>Status</th><td>{html.escape(fm.get('status', ''))}</td></tr>
    <tr><th>How it was written</th><td>Drafted with Claude at the author's direction. Every source is listed, and every change of meaning is recorded in Appendix C.</td></tr>
    <tr><th>Read online</th><td>securepride.org/research/{slug}/</td></tr>
  </table>
  {epigraph}
  <p class="colophon">Every version of this paper is kept in {REPO}/tree/main/docs/research/{slug}. This PDF was built from v{fm['version']}.md with scripts/research/build_paper_pdf.py.</p>
</section>
<nav class="toc"><h2>Contents</h2><ol>{toc}</ol></nav>
<main>{body}</main>
</body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    weasyprint.HTML(string=doc, base_url=str(md_path.parent)).write_pdf(out_path, pdf_variant="pdf/ua-1")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"wrote {sys.argv[2]}")
