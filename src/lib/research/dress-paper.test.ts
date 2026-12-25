import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { dressPaper, dressTable, linkCitations, linkUrls } from './dress-paper';

describe('citations', () => {
  it('links a single citation and a list', () => {
    const html = linkCitations('<p>trial [6] and threats [10, 11].</p>');
    expect(html).toContain('href="#ref-6"');
    expect(html).toContain('href="#ref-10"');
    expect(html).toContain('href="#ref-11"');
    expect(html.split(/<[^>]*>/).join('')).toBe('trial [6] and threats [10, 11].');
  });
  it('leaves code and links alone', () => {
    const html = '<p><code>rows[0]</code> <a href="/x">see [2]</a></p>';
    expect(linkCitations(html)).toBe(html);
  });
});

describe('reference URLs', () => {
  it('links a bare URL and keeps the words after it', () => {
    const html = linkUrls('<li>Report. https://example.org/a.pdf (summary only.)</li>');
    expect(html).toContain('<a href="https://example.org/a.pdf">https://example.org/a.pdf</a> (summary only.)');
  });
});

describe('tables', () => {
  const table =
    '<table><thead><tr><th>Part</th><th>Status</th></tr></thead><tbody>' +
    '<tr><td>The box</td><td>In the repository</td></tr>' +
    '<tr><td>Image</td><td>Partly in place</td></tr></tbody></table>';
  it('becomes a matrix with row headers, labels and grade words', () => {
    const html = dressTable(table);
    expect(html).toMatch(/^<table class="matrix matrix--compact paper-table" tabindex="0">/);
    expect(html).toContain('<th scope="col">Part</th>');
    expect(html).toContain('<th scope="row">The box</th>');
    expect(html).toContain('data-label="Status"><span class="grade grade--verified">In the repository</span>');
    expect(html).toContain('grade--partial');
  });
});

describe('dressPaper', () => {
  const html =
    '<h1>Title</h1><p>Subtitle</p><blockquote><p>Epigraph</p></blockquote>' +
    '<h2 id="abstract">Abstract</h2><p>See [1].</p>' +
    '<h2 id="references">References</h2><ol><li>A source. https://example.org/x</li></ol>';
  it('drops the title block and marks the epigraph', () => {
    expect(dressPaper(html)).toMatch(/^<blockquote class="paper-epigraph">/);
  });
  it('numbers references and links citations to them', () => {
    const out = dressPaper(html);
    expect(out).toContain('<ol class="paper-references"><li id="ref-1">');
    expect(out).toContain('href="#ref-1"');
    expect(out).toContain('<a href="https://example.org/x">');
  });
});

describe('the published paper', () => {
  const paper = readFileSync(new URL('../../../docs/research/full-duplex/v0.3.0.md', import.meta.url), 'utf8');
  it('cites only references that exist', () => {
    const refs = paper.split('## References')[1].split('\n## ')[0];
    const count = [...refs.matchAll(/^(\d+)\. /gm)].length;
    const cited = [...paper.matchAll(/\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g)].flatMap((m) => m[1].split(',').map(Number));
    expect(count).toBe(16);
    for (const n of cited) expect(n).toBeLessThanOrEqual(count);
  });
  it('is the version the site and PDF say it is', () => {
    expect(paper).toMatch(/^version: 0\.3\.0$/m);
  });
});
