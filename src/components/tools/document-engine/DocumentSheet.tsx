/**
 * The printed page: what "Save as PDF" produces.
 *
 * Every string is rendered as a React text node (escaped). Styling lives in
 * src/styles/site-document.css under .docsheet, so the screen preview and the
 * print output use the same rules.
 */
import DocumentMark from './DocumentMark';
import { parseInline, parseMarkdown, type Block } from './markdown';
import type { DocumentDraft, Template } from './templates';
import { templateHasField } from './templates';

function Inline({ text }: { text: string }) {
  return (
    <>
      {parseInline(text).map((part, i) => {
        if (part.kind === 'strong') return <strong key={i}>{part.text}</strong>;
        if (part.kind === 'code') return <code key={i}>{part.text}</code>;
        return <span key={i}>{part.text}</span>;
      })}
    </>
  );
}

function SheetBlock({ block }: { block: Block }) {
  switch (block.type) {
    case 'h1':
      return <h3 className="docsheet__h1"><Inline text={block.text} /></h3>;
    case 'h2':
      return <h4 className="docsheet__h2"><Inline text={block.text} /></h4>;
    case 'h3':
      return <h5 className="docsheet__h3"><Inline text={block.text} /></h5>;
    case 'paragraph':
      return <p><Inline text={block.text} /></p>;
    case 'quote':
      return <blockquote className="docsheet__quote"><Inline text={block.text} /></blockquote>;
    case 'list': {
      const items = block.items.map((item, i) => <li key={i}><Inline text={item} /></li>);
      return block.ordered ? <ol>{items}</ol> : <ul>{items}</ul>;
    }
    case 'code':
      return <pre className="docsheet__code"><code>{block.text}</code></pre>;
    case 'rule':
      return <hr className="docsheet__rule" />;
    case 'copy':
      return (
        <div className="docsheet__copy">
          <p className="docsheet__copy-label">{block.label}</p>
          <p className="docsheet__copy-text"><Inline text={block.text} /></p>
        </div>
      );
    case 'compare':
      return (
        <div className="docsheet__compare">
          <p className="docsheet__dont"><span className="docsheet__verdict">Don’t</span><Inline text={block.dont} /></p>
          <p className="docsheet__do"><span className="docsheet__verdict">Do</span><Inline text={block.do} /></p>
        </div>
      );
    default:
      return null;
  }
}

interface Props {
  template: Template;
  draft: DocumentDraft;
}

/**
 * Heading levels: the page's h1 is the tool's own title, so the document
 * title is an h2 and body headings step down from it (# → h3, ## → h4,
 * ### → h5). The outline stays unbroken on screen and in the printed PDF.
 */
export default function DocumentSheet({ template, draft }: Props) {
  const blocks = parseMarkdown(draft.body);
  const showLead = templateHasField(template, 'lead') && draft.lead.trim() !== '';
  const title = draft.title.trim() || 'Untitled document';

  return (
    <article className="docsheet" aria-label={`Preview: ${title}`}>
      <header className="docsheet__masthead">
        <span className="docsheet__brand">
          <DocumentMark size={30} />
          <span className="docsheet__wordmark">Secure Pride</span>
        </span>
        <span className="docsheet__domain">securepride.org</span>
      </header>

      <div className="docsheet__titleblock">
        <p className="docsheet__kicker">{template.kicker}</p>
        <h2 className="docsheet__title">{title}</h2>
        {draft.subtitle.trim() && <p className="docsheet__subtitle">{draft.subtitle}</p>}
        <span className="docsheet__seam" aria-hidden="true" />
      </div>

      {showLead && <p className="docsheet__lead">{draft.lead}</p>}

      <div className="docsheet__body">
        {blocks.map((block, i) => <SheetBlock key={i} block={block} />)}
      </div>

      <footer className="docsheet__footer">
        <span className="docsheet__brand docsheet__brand--small">
          <DocumentMark size={16} />
          <span>{draft.footer}</span>
        </span>
        <span>securepride.org</span>
      </footer>
    </article>
  );
}
