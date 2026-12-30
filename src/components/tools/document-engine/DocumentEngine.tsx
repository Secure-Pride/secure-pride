/**
 * Document Engine — write in a Markdown subset, see the printed page, save it
 * as a PDF from the browser's print dialog.
 *
 * Side effects: window.print() on request. Nothing else: no storage, no
 * network, no analytics. Closing the tab discards the draft, and the page
 * says so.
 *
 * Layout and colours: src/styles/site-document.css (porcelain shell, charcoal
 * boundary plate, as on the scanner page; DECISION-014, DECISION-025).
 */
import { useState } from 'react';
import DocumentSheet from './DocumentSheet';
import {
  SAMPLE_DRAFT,
  TEMPLATES,
  TEMPLATE_ORDER,
  defaultFooter,
  isTemplateKey,
  type DocumentDraft,
  type FieldId,
  type TemplateKey,
} from './templates';

type View = 'edit' | 'both' | 'preview';

const VIEWS: readonly { key: View; label: string }[] = [
  { key: 'edit', label: 'Edit' },
  { key: 'both', label: 'Both' },
  { key: 'preview', label: 'Preview' },
];

function initialDraft(): DocumentDraft {
  return { ...SAMPLE_DRAFT, footer: defaultFooter(new Date().getFullYear()) };
}

export default function DocumentEngine() {
  const [templateKey, setTemplateKey] = useState<TemplateKey>('brand_guide');
  const [draft, setDraft] = useState<DocumentDraft>(initialDraft);
  const [view, setView] = useState<View>('both');

  const template = TEMPLATES[templateKey];
  const update = (id: FieldId, value: string) => setDraft((prev) => ({ ...prev, [id]: value }));
  const showEditor = view !== 'preview';
  const showPreview = view !== 'edit';

  return (
    <div className="docengine">
      <aside className="docengine-plate" aria-labelledby="docengine-boundary">
        <h2 id="docengine-boundary">Before you use it</h2>
        <p>
          This runs only in your browser. Nothing you type is saved or sent
          anywhere, so closing the tab discards the draft. Keep a copy of your
          text somewhere you control.
        </p>
        <p>
          Documents made here carry Secure Pride’s name and mark. They are
          Secure Pride documents only when Secure Pride issues them.
        </p>
      </aside>

      <div className="docengine-controls" role="group" aria-label="Document settings">
        <div className="docengine-controls__field">
          <label htmlFor="docengine-template" className="k-label">Template</label>
          <select
            id="docengine-template"
            className="docengine-select"
            value={templateKey}
            onChange={(e) => { if (isTemplateKey(e.target.value)) setTemplateKey(e.target.value); }}
          >
            {TEMPLATE_ORDER.map((key) => <option key={key} value={key}>{TEMPLATES[key].name}</option>)}
          </select>
        </div>

        <div className="docengine-controls__field">
          <span className="k-label" id="docengine-view-label">Show</span>
          <div className="docengine-toggle" role="group" aria-labelledby="docengine-view-label">
            {VIEWS.map((v) => (
              <button
                key={v.key}
                type="button"
                className="docengine-toggle__option"
                aria-pressed={view === v.key}
                onClick={() => setView(v.key)}
              >
                {v.label}
              </button>
            ))}
          </div>
        </div>

        <button type="button" className="k-button k-button--opal docengine-controls__print" onClick={() => window.print()}>
          Save as PDF
        </button>
      </div>

      <p className="docengine-hint">
        Save as PDF opens your browser’s print dialog. Choose “Save as PDF” as
        the destination. Only the document prints.
      </p>

      <div className={`docengine-work docengine-work--${view}`}>
        {showEditor && (
          <form className="docengine-editor" aria-label="Document text" onSubmit={(e) => e.preventDefault()}>
            <p className="docengine-hint">
              Switching templates keeps your text. In the body, use <code>## Heading</code>,
              {' '}<code>- list item</code>, <code>**bold**</code>, <code>[Label]: text</code> for a
              labelled block, and <code>✗ don’t | ✓ do</code> for a pair.
            </p>
            {template.fields.map((field) => {
              const id = `docengine-${field.id}`;
              return (
                <div key={field.id} className="docengine-editor__field">
                  <label htmlFor={id} className="k-label">{field.label}</label>
                  {field.kind === 'text' ? (
                    <input
                      id={id}
                      type="text"
                      className="docengine-input"
                      value={draft[field.id]}
                      placeholder={field.placeholder}
                      autoComplete="off"
                      onChange={(e) => update(field.id, e.target.value)}
                    />
                  ) : (
                    <textarea
                      id={id}
                      className={`docengine-input docengine-input--${field.kind}`}
                      value={draft[field.id]}
                      placeholder={field.placeholder}
                      rows={field.kind === 'markdown' ? 18 : 4}
                      spellCheck
                      onChange={(e) => update(field.id, e.target.value)}
                    />
                  )}
                </div>
              );
            })}
          </form>
        )}

        {/* Always mounted so printing works from any view; hidden on screen
            only when the view is Edit. */}
        <div className={`docengine-preview${showPreview ? '' : ' docengine-preview--screen-hidden'}`}>
          <DocumentSheet template={template} draft={draft} />
        </div>
      </div>
    </div>
  );
}
