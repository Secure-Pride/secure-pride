/**
 * The Document Engine's Markdown subset, as a pure parser.
 *
 * Output is plain data (blocks and inline segments). The React layer renders
 * every string as a text node, so nothing typed here can become HTML:
 * no innerHTML, no dangerouslySetInnerHTML, no URL handling.
 *
 * Supported:
 *   # / ## / ###            headings
 *   - item, * item, 1. item lists (ordered when the first item is numbered)
 *   > quote                 one-line quote
 *   ``` … ```               code block
 *   --- or ***              rule
 *   [Label]: text           labelled copy block
 *   ✗ don't | ✓ do          do / don't pair
 *   **bold**, `code`        inline
 */

export type Block =
  | { type: 'h1' | 'h2' | 'h3' | 'paragraph' | 'quote'; text: string }
  | { type: 'list'; ordered: boolean; items: string[] }
  | { type: 'code'; text: string; lang: string }
  | { type: 'rule' }
  | { type: 'copy'; label: string; text: string }
  | { type: 'compare'; dont: string; do: string };

export type Inline = { kind: 'text' | 'strong' | 'code'; text: string };

/** An opening fence: three or more backticks, then an optional language. */
const FENCE_OPEN = /^(`{3,})(.*)$/;
const RULE = /^(?:-{3,}|\*{3,})$/;
const HEADING = /^(#{1,3})\s+(.+)$/;
const BULLET = /^[-*•]\s+(.*)$/;
const NUMBERED = /^\d+[.)]\s+(.*)$/;
const COPY = /^\[([^\]]+)\]:\s*(.+)$/;
const HEADING_TYPE = ['h1', 'h2', 'h3'] as const;
const DONT_MARK = /^[✗✘]\s*/;
const DO_MARK = /^[✓✔]\s*/;

/** A line closes a code block only when it is a run of at least as many
 *  backticks as opened it, with nothing after it but spaces. So ``` inside a
 *  ```` block, or ```js inside a ``` block, stays as code. */
function closesFence(line: string, fence: number): boolean {
  const match = /^(`+)$/.exec(line);
  return match !== null && match[1].length >= fence;
}

/** Parse a do / don't pair: "✗ left | ✓ right". Null when the line is not one. */
function parseCompare(line: string): { dont: string; do: string } | null {
  const bar = line.indexOf('|');
  if (bar < 0) return null;
  const left = line.slice(0, bar).trim();
  const right = line.slice(bar + 1).trim();
  if (!DONT_MARK.test(left) || !DO_MARK.test(right)) return null;
  return { dont: left.replace(DONT_MARK, ''), do: right.replace(DO_MARK, '') };
}

export function parseMarkdown(source: string): Block[] {
  const blocks: Block[] = [];
  const lines = source.replace(/\r\n?/g, '\n').split('\n');

  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let code: { fence: number; lang: string; lines: string[] } | null = null;

  const flush = (): void => {
    if (paragraph.length > 0) {
      blocks.push({ type: 'paragraph', text: paragraph.join(' ') });
      paragraph = [];
    }
    if (list && list.items.length > 0) {
      blocks.push({ type: 'list', ordered: list.ordered, items: list.items });
    }
    list = null;
  };

  for (const raw of lines) {
    const line = raw.trim();

    if (code) {
      if (closesFence(line, code.fence)) {
        blocks.push({ type: 'code', text: code.lines.join('\n').replace(/\n+$/, ''), lang: code.lang });
        code = null;
      } else {
        code.lines.push(raw);
      }
      continue;
    }
    const open = FENCE_OPEN.exec(line);
    if (open) {
      flush();
      code = { fence: open[1].length, lang: open[2].trim(), lines: [] };
      continue;
    }
    if (line === '') {
      flush();
      continue;
    }
    if (RULE.test(line)) {
      flush();
      blocks.push({ type: 'rule' });
      continue;
    }

    const heading = HEADING.exec(line);
    if (heading) {
      flush();
      const type = HEADING_TYPE[heading[1].length - 1];
      blocks.push({ type, text: heading[2].trim() });
      continue;
    }

    if (line.startsWith('>')) {
      flush();
      blocks.push({ type: 'quote', text: line.replace(/^>\s*/, '') });
      continue;
    }

    const compare = parseCompare(line);
    if (compare) {
      flush();
      blocks.push({ type: 'compare', ...compare });
      continue;
    }

    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    if (bullet || numbered) {
      const item = (bullet ?? numbered)![1];
      if (paragraph.length > 0) {
        blocks.push({ type: 'paragraph', text: paragraph.join(' ') });
        paragraph = [];
      }
      if (!list) list = { ordered: Boolean(numbered), items: [] };
      list.items.push(item);
      continue;
    }

    const copy = COPY.exec(line);
    if (copy) {
      flush();
      blocks.push({ type: 'copy', label: copy[1].trim(), text: copy[2].trim() });
      continue;
    }

    if (list) flush();
    paragraph.push(line);
  }

  // An unclosed fence keeps its text rather than dropping it.
  if (code) blocks.push({ type: 'code', text: code.lines.join('\n').replace(/\n+$/, ''), lang: code.lang });
  flush();
  return blocks;
}

/** Split a line into text, **strong** and `code` segments. Unpaired markers
 *  stay as literal text. */
export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  const pattern = /\*\*(.+?)\*\*|`([^`]+)`/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const start = match.index ?? 0;
    if (start > last) out.push({ kind: 'text', text: text.slice(last, start) });
    if (match[1] !== undefined) out.push({ kind: 'strong', text: match[1] });
    else out.push({ kind: 'code', text: match[2] });
    last = start + match[0].length;
  }
  if (last < text.length) out.push({ kind: 'text', text: text.slice(last) });
  return out;
}
