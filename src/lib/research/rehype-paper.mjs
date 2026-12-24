/**
 * Rehype plugin for research papers in docs/research/ (see DECISION-024).
 *
 * The Markdown file is the paper of record; this plugin only dresses its
 * HTML for securepride.org, so the file reads the same on GitHub and on the
 * site. It touches no file outside docs/research/.
 *
 * What it does, in order:
 *   1. Drops the title block (the h1 and the lines before the epigraph or the
 *      first h2). The page head renders the title from front matter instead.
 *   2. Marks the first blockquote as the epigraph.
 *   3. Turns each table into the site's `table.matrix`: first cell of a body
 *      row becomes a row header, and every cell gets a data-label so phones
 *      can restack rows (site-editorial.css).
 *   4. Wraps an exact evidence-grade word in a table cell in the site's
 *      `.grade` label (site-policy.css). The word stays the text.
 *   5. Links citations like [6] or [10, 11] to their reference.
 *   6. Gives each item of the References list an id (ref-N) and links its
 *      bare https URLs.
 *
 * Pure: no imports, no network, no file access. Exported helpers are tested
 * in tests/research/rehype-paper.test.ts.
 */

const GRADES = new Map([
  ['In the repository', 'grade--verified'],
  ['Partly in place', 'grade--partial'],
  ["Owner's statement", 'grade--stated'],
  ['Not yet in place', 'grade--gap'],
]);

const CITATION = /\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g;
const URL_IN_TEXT = /(https:\/\/[^\s<>()]+[^\s<>().,;:])/g;
const SKIP_INSIDE = new Set(['a', 'code', 'pre']);

/** @param {any} node */
export function textOf(node) {
  if (!node) return '';
  if (node.type === 'text') return node.value;
  return (node.children ?? []).map(textOf).join('');
}

const el = (tagName, properties, children) => ({ type: 'element', tagName, properties, children });
const text = (value) => ({ type: 'text', value });
const isEl = (node, tag) => node?.type === 'element' && (!tag || node.tagName === tag);

/** Split one text value into text and citation nodes. */
export function citationNodes(value) {
  const out = [];
  let last = 0;
  for (const match of value.matchAll(CITATION)) {
    if (match.index > last) out.push(text(value.slice(last, match.index)));
    const numbers = match[1].split(',').map((n) => n.trim());
    const inner = [text('[')];
    numbers.forEach((n, i) => {
      if (i > 0) inner.push(text(', '));
      inner.push(el('a', { href: `#ref-${n}`, ariaLabel: `Reference ${n}` }, [text(n)]));
    });
    inner.push(text(']'));
    out.push(el('span', { className: ['cite'] }, inner));
    last = match.index + match[0].length;
  }
  if (last === 0) return null;
  if (last < value.length) out.push(text(value.slice(last)));
  return out;
}

/** Split one text value into text and link nodes for bare https URLs. */
export function urlNodes(value) {
  const parts = value.split(URL_IN_TEXT);
  if (parts.length === 1) return null;
  return parts
    .filter((part) => part !== '')
    .map((part) => (/^https:\/\//.test(part) ? el('a', { href: part }, [text(part)]) : text(part)));
}

/** Replace text children of a node (recursively) using fn; skips links and code. */
function rewriteText(node, fn) {
  if (!node.children) return;
  const next = [];
  for (const child of node.children) {
    if (child.type === 'text') {
      next.push(...(fn(child.value) ?? [child]));
    } else {
      if (isEl(child) && !SKIP_INSIDE.has(child.tagName)) rewriteText(child, fn);
      next.push(child);
    }
  }
  node.children = next;
}

function dressTable(table) {
  table.properties = { ...table.properties, className: ['matrix', 'matrix--compact', 'paper-table'], tabIndex: 0 };
  const thead = table.children.find((c) => isEl(c, 'thead'));
  const headRow = thead?.children.find((c) => isEl(c, 'tr'));
  const labels = (headRow?.children ?? []).filter((c) => isEl(c)).map((c) => textOf(c).trim());
  headRow?.children.filter((c) => isEl(c, 'th')).forEach((th) => {
    th.properties = { ...th.properties, scope: 'col' };
  });
  const tbody = table.children.find((c) => isEl(c, 'tbody'));
  for (const row of tbody?.children ?? []) {
    if (!isEl(row, 'tr')) continue;
    row.children.filter((c) => isEl(c)).forEach((cell, i) => {
      if (i === 0) {
        cell.tagName = 'th';
        cell.properties = { ...cell.properties, scope: 'row' };
      } else {
        cell.properties = { ...cell.properties, dataLabel: labels[i] ?? '' };
      }
      const word = textOf(cell).trim();
      if (i > 0 && GRADES.has(word)) {
        cell.children = [el('span', { className: ['grade', GRADES.get(word)] }, [text(word)])];
      }
    });
  }
}

function numberReferences(root) {
  const kids = root.children;
  const head = kids.findIndex((c) => isEl(c, 'h2') && textOf(c).trim() === 'References');
  if (head < 0) return;
  const list = kids.slice(head + 1).find((c) => isEl(c, 'ol') || isEl(c, 'h2'));
  if (!isEl(list, 'ol')) return;
  list.properties = { ...list.properties, className: ['paper-references'] };
  let n = Number(list.properties.start ?? 1);
  for (const item of list.children) {
    if (!isEl(item, 'li')) continue;
    item.properties = { ...item.properties, id: `ref-${n}` };
    rewriteText(item, urlNodes);
    n += 1;
  }
}

function dropTitleBlock(root) {
  const firstKept = root.children.findIndex((c) => isEl(c, 'blockquote') || isEl(c, 'h2'));
  if (firstKept <= 0) return;
  root.children = root.children.slice(firstKept);
}

export function dressPaper(root) {
  dropTitleBlock(root);
  const epigraph = root.children.find((c) => isEl(c, 'blockquote'));
  if (epigraph && !root.children.slice(0, root.children.indexOf(epigraph)).some((c) => isEl(c, 'h2'))) {
    epigraph.properties = { ...epigraph.properties, className: ['paper-epigraph'] };
  }
  const walk = (node) => {
    for (const child of node.children ?? []) {
      if (isEl(child, 'table')) dressTable(child);
      else walk(child);
    }
  };
  walk(root);
  numberReferences(root);
  for (const child of root.children) {
    if (isEl(child) && !child.properties?.className?.includes('paper-references')) {
      rewriteText(child, citationNodes);
    }
  }
  return root;
}

/** The plugin: acts only on Markdown files under docs/research/. */
export default function rehypePaper() {
  return (tree, file) => {
    const path = String(file?.path ?? file?.history?.at(-1) ?? '').replaceAll('\\', '/');
    if (!path.includes('/docs/research/')) return;
    dressPaper(tree);
  };
}
