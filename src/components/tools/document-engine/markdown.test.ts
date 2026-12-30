import { describe, expect, it } from 'vitest';
import { parseInline, parseMarkdown } from './markdown';
import { SAMPLE_DRAFT, TEMPLATES, TEMPLATE_ORDER, defaultFooter, templateHasField } from './templates';

describe('parseMarkdown', () => {
  it('reads headings, paragraphs and rules', () => {
    expect(parseMarkdown('# One\n## Two\n### Three\n\nA line\nwrapped.\n\n---')).toEqual([
      { type: 'h1', text: 'One' },
      { type: 'h2', text: 'Two' },
      { type: 'h3', text: 'Three' },
      { type: 'paragraph', text: 'A line wrapped.' },
      { type: 'rule' },
    ]);
  });

  it('keeps list type from the first item and ends a list at a blank line', () => {
    expect(parseMarkdown('1. a\n2. b\n\n- c')).toEqual([
      { type: 'list', ordered: true, items: ['a', 'b'] },
      { type: 'list', ordered: false, items: ['c'] },
    ]);
  });

  it('separates a paragraph from a list that follows it directly', () => {
    expect(parseMarkdown('Intro\n- item')).toEqual([
      { type: 'paragraph', text: 'Intro' },
      { type: 'list', ordered: false, items: ['item'] },
    ]);
  });

  it('keeps code verbatim, including Markdown and HTML inside it', () => {
    const blocks = parseMarkdown('```sh\n# not a heading\n<b>x</b>\n```');
    expect(blocks).toEqual([{ type: 'code', lang: 'sh', text: '# not a heading\n<b>x</b>' }]);
  });

  it('closes a fence only on a matching run of backticks', () => {
    expect(parseMarkdown('````md\n```\n# inside\n````\nafter')).toEqual([
      { type: 'code', lang: 'md', text: '```\n# inside' },
      { type: 'paragraph', text: 'after' },
    ]);
    expect(parseMarkdown('```\n```js\n```')).toEqual([{ type: 'code', lang: '', text: '```js' }]);
  });

  it('keeps the text of an unclosed code fence', () => {
    expect(parseMarkdown('```\nleft open')).toEqual([{ type: 'code', lang: '', text: 'left open' }]);
  });

  it('reads copy blocks, quotes and do / don\'t pairs', () => {
    expect(parseMarkdown('[Headline]: Hello\n> Said once\n✗ bad | ✓ good')).toEqual([
      { type: 'copy', label: 'Headline', text: 'Hello' },
      { type: 'quote', text: 'Said once' },
      { type: 'compare', dont: 'bad', do: 'good' },
    ]);
  });

  it('treats a bar without both marks as a paragraph', () => {
    expect(parseMarkdown('a | b')).toEqual([{ type: 'paragraph', text: 'a | b' }]);
  });

  it('carries markup as plain text, never as HTML', () => {
    const blocks = parseMarkdown('<img src=x onerror=alert(1)>');
    expect(blocks).toEqual([{ type: 'paragraph', text: '<img src=x onerror=alert(1)>' }]);
  });

  it('normalises Windows line endings', () => {
    expect(parseMarkdown('# A\r\nB')).toEqual([
      { type: 'h1', text: 'A' },
      { type: 'paragraph', text: 'B' },
    ]);
  });
});

describe('parseInline', () => {
  it('splits strong and code segments', () => {
    expect(parseInline('a **b** `c` d')).toEqual([
      { kind: 'text', text: 'a ' },
      { kind: 'strong', text: 'b' },
      { kind: 'text', text: ' ' },
      { kind: 'code', text: 'c' },
      { kind: 'text', text: ' d' },
    ]);
  });

  it('leaves unpaired markers as text', () => {
    expect(parseInline('2 ** 3 and `x')).toEqual([{ kind: 'text', text: '2 ** 3 and `x' }]);
  });
});

describe('templates', () => {
  it('lists every template once, each with a title, body and footer', () => {
    expect(new Set(TEMPLATE_ORDER).size).toBe(Object.keys(TEMPLATES).length);
    for (const key of TEMPLATE_ORDER) {
      for (const id of ['title', 'body', 'footer'] as const) {
        expect(templateHasField(TEMPLATES[key], id)).toBe(true);
      }
    }
  });

  it('claims no licence in the default footer (DECISION-024)', () => {
    expect(defaultFooter(2027)).toBe('© 2027 Secure Pride');
    expect(defaultFooter(2027)).not.toMatch(/CC|licen[cs]e/i);
  });

  it('keeps the retired tagline out of the sample', () => {
    expect(JSON.stringify(SAMPLE_DRAFT)).not.toMatch(/draw the line/i);
  });
});
