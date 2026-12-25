/**
 * Dresses a research paper's rendered HTML for securepride.org
 * (DECISION-024).
 *
 * The Markdown file in docs/research/ is the paper of record. The page asks
 * Astro for its HTML (`compiledContent()`) and passes it through here, so the
 * file reads the same on GitHub and on the site. This changes no words.
 *
 * Input is HTML that Astro rendered from a Markdown file committed to this
 * repository, never anything a visitor sends, which is why the page may set
 * it as HTML.
 *
 * What it does, in order:
 *   1. Drops the title block (everything before the epigraph or the first
 *      h2). The page head renders the title instead.
 *   2. Marks that first blockquote as the epigraph.
 *   3. Turns each table into the site's `table.matrix`: the first cell of a
 *      body row becomes a row header, every other cell gets a data-label so
 *      phones can restack rows (site-editorial.css).
 *   4. Wraps an evidence-grade word that fills a cell in the site's `.grade`
 *      label (site-policy.css). The word stays the text.
 *   5. Gives each item of the References list an id (ref-N) and links its
 *      bare https URLs.
 *   6. Links citations like [6] or [10, 11] to their reference.
 *
 * Pure: string in, string out. Tested in dress-paper.test.ts.
 */

export const GRADES: Readonly<Record<string, string>> = {
  'In the repository': 'grade--verified',
  'Partly in place': 'grade--partial',
  "Owner's statement": 'grade--stated',
  'Owner’s statement': 'grade--stated',
  'Not yet in place': 'grade--gap',
};

const CITATION = /\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g;
const BARE_URL = /(https:\/\/[^\s<>()"]+[^\s<>()".,;:])/g;

/**
 * The visible text of a cell, for comparing it with a grade word and for a
 * data-label. Not a sanitizer: the result is only compared, or escaped by
 * escapeAttr before it goes back into the HTML.
 */
const cellText = (html: string) =>
  html
    .split(/<[^>]*>/)
    .join('')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&amp;/g, '&')
    .trim();

const escapeAttr = (value: string) =>
  value.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Apply fn to text between tags, skipping <a>, <code> and <pre> contents. */
function mapText(html: string, fn: (text: string) => string): string {
  return html
    .split(/(<(?:a|code|pre)\b[^>]*>[\s\S]*?<\/(?:a|code|pre)>|<[^>]+>)/)
    .map((part) => (part.startsWith('<') ? part : fn(part)))
    .join('');
}

export function linkCitations(html: string): string {
  return mapText(html, (text) =>
    text.replace(CITATION, (_, list: string) => {
      const links = list
        .split(',')
        .map((n) => n.trim())
        .map((n) => `<a href="#ref-${n}" aria-label="Reference ${n}">${n}</a>`)
        .join(', ');
      return `<span class="cite">[${links}]</span>`;
    }),
  );
}

export function linkUrls(html: string): string {
  return mapText(html, (text) => text.replace(BARE_URL, '<a href="$1">$1</a>'));
}

const addClass = (openTag: string, cls: string) =>
  /\sclass="/.test(openTag)
    ? openTag.replace(/\sclass="([^"]*)"/, ` class="$1 ${cls}"`)
    : openTag.replace(/^<(\w+)/, `<$1 class="${cls}"`);

function dressCell(cell: string, label: string, first: boolean): string {
  const m = cell.match(/^<td([^>]*)>([\s\S]*)<\/td>$/);
  if (!m) return cell;
  const [, attrs, inner] = m;
  if (first) return `<th scope="row"${attrs}>${inner}</th>`;
  const word = cellText(inner);
  const grade = GRADES[word];
  const body = grade ? `<span class="grade ${grade}">${escapeAttr(word)}</span>` : inner;
  return `<td${attrs} data-label="${escapeAttr(label)}">${body}</td>`;
}

export function dressTable(table: string): string {
  const head = table.match(/<thead[^>]*>([\s\S]*?)<\/thead>/);
  const labels = head ? [...head[1].matchAll(/<th[^>]*>([\s\S]*?)<\/th>/g)].map((m) => cellText(m[1])) : [];
  let out = table.replace(/^<table[^>]*>/, (open) => addClass(open, 'matrix matrix--compact paper-table').replace(/>$/, ' tabindex="0">'));
  out = out.replace(/<thead[^>]*>[\s\S]*?<\/thead>/, (h) => h.replace(/<th(?=[\s>])(?![^>]*scope=)/g, '<th scope="col"'));
  out = out.replace(/<tbody[^>]*>[\s\S]*?<\/tbody>/, (body) =>
    body.replace(/<tr[^>]*>[\s\S]*?<\/tr>/g, (row) => {
      let i = 0;
      return row.replace(/<td[^>]*>[\s\S]*?<\/td>/g, (cell) => {
        const dressed = dressCell(cell, labels[i] ?? '', i === 0);
        i += 1;
        return dressed;
      });
    }),
  );
  return out;
}

export function dressPaper(html: string): string {
  let out = html;
  const quote = out.search(/<blockquote\b/);
  const firstH2 = out.search(/<h2\b/);
  const start = quote >= 0 && (firstH2 < 0 || quote < firstH2) ? quote : firstH2;
  if (start > 0) out = out.slice(start);
  if (quote >= 0 && (firstH2 < 0 || quote < firstH2)) {
    out = out.replace(/<blockquote\b[^>]*>/, (open) => addClass(open, 'paper-epigraph'));
  }
  out = out.replace(/<table\b[\s\S]*?<\/table>/g, dressTable);

  const refsHead = out.search(/<h2\b[^>]*>\s*References\s*<\/h2>/);
  if (refsHead < 0) return linkCitations(out);
  const before = out.slice(0, refsHead);
  let refs = out.slice(refsHead);
  refs = refs.replace(/<ol\b[^>]*>[\s\S]*?<\/ol>/, (list) => {
    let n = 0;
    const open = list.match(/^<ol\b[^>]*>/)![0];
    const startAt = Number(open.match(/start="(\d+)"/)?.[1] ?? 1);
    return addClass(open, 'paper-references') + linkUrls(list.slice(open.length)).replace(/<li\b([^>]*)>/g, (_, attrs: string) => `<li id="ref-${startAt + n++}"${attrs}>`);
  });
  return linkCitations(before) + refs;
}
