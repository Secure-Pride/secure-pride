import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import rehypePaper, { citationNodes, dressPaper, textOf, urlNodes } from './rehype-paper.mjs';

const el = (tagName: string, children: unknown[] = [], properties = {}) => ({ type: 'element', tagName, properties, children });
const t = (value: string) => ({ type: 'text', value });

describe('citations', () => {
  it('links a single citation and a list of citations', () => {
    const nodes = citationNodes('trial [6] and threats [10, 11].')!;
    const html = JSON.stringify(nodes);
    expect(html).toContain('#ref-6');
    expect(html).toContain('#ref-10');
    expect(html).toContain('#ref-11');
    expect(nodes.map(textOf).join('')).toBe('trial [6] and threats [10, 11].');
  });
  it('leaves text without citations alone', () => {
    expect(citationNodes('no brackets here')).toBeNull();
  });
});

describe('reference URLs', () => {
  it('links a bare https URL and keeps trailing words', () => {
    const nodes = urlNodes('Report. https://example.org/a.pdf (summary only.)')!;
    const link = nodes.find((n: any) => n.tagName === 'a') as any;
    expect(link.properties.href).toBe('https://example.org/a.pdf');
    expect(nodes.map(textOf).join('')).toBe('Report. https://example.org/a.pdf (summary only.)');
  });
});

describe('dressPaper', () => {
  const tree = () => ({
    type: 'root',
    children: [
      el('h1', [t('Title')]),
      el('p', [t('Subtitle')]),
      el('blockquote', [el('p', [t('Epigraph')])]),
      el('h2', [t('Status')]),
      el('table', [
        el('thead', [el('tr', [el('th', [t('Part')]), el('th', [t('Status')])])]),
        el('tbody', [el('tr', [el('td', [t('The box')]), el('td', [t('In the repository')])]), el('tr', [el('td', [t('Image')]), el('td', [t('Partly in place')])])]),
      ]),
      el('p', [t('See [1].')]),
      el('h2', [t('References')]),
      el('ol', [el('li', [t('A source. https://example.org/x')])]),
    ],
  });

  it('drops the title block and marks the epigraph', () => {
    const root = dressPaper(tree());
    expect(root.children[0].tagName).toBe('blockquote');
    expect(root.children[0].properties.className).toEqual(['paper-epigraph']);
  });

  it('turns tables into matrices with row headers, labels and grade words', () => {
    const root = dressPaper(tree());
    const json = JSON.stringify(root);
    expect(json).toContain('"matrix"');
    expect(json).toContain('"grade--verified"');
    expect(json).toContain('"grade--partial"');
    expect(json).toContain('"dataLabel":"Status"');
    expect(json).toContain('"scope":"row"');
  });

  it('numbers references and links citations to them', () => {
    const json = JSON.stringify(dressPaper(tree()));
    expect(json).toContain('"id":"ref-1"');
    expect(json).toContain('#ref-1');
    expect(json).toContain('"href":"https://example.org/x"');
  });

  it('ignores files outside docs/research', () => {
    const root = tree();
    rehypePaper()(root, { path: '/repo/src/pages/other.md' });
    expect(root.children[0].tagName).toBe('h1');
  });
});

describe('the published paper', () => {
  const paper = readFileSync(new URL('../../../docs/research/full-duplex/v0.3.0.md', import.meta.url), 'utf8');
  it('cites only references that exist', () => {
    const refs = paper.split('## References')[1].split('\n## ')[0];
    const count = [...refs.matchAll(/^(\d+)\. /gm)].length;
    const cited = [...paper.matchAll(/\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g)].flatMap((m) => m[1].split(',').map(Number));
    expect(count).toBeGreaterThan(0);
    for (const n of cited) expect(n).toBeLessThanOrEqual(count);
  });
  it('is the version the site and PDF say it is', () => {
    expect(paper).toMatch(/^version: 0\.3\.0$/m);
  });
});
