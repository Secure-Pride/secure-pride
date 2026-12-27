/**
 * Document Engine templates.
 *
 * Every template draws from one shared set of field ids (title, subtitle,
 * lead, body, footer), so switching templates relabels fields instead of
 * discarding what someone has typed. A template that has no lead simply does
 * not show it; the text stays in state and returns when they switch back.
 *
 * Pure data: no DOM, no network.
 */

export type FieldId = 'title' | 'subtitle' | 'lead' | 'body' | 'footer';
export type FieldKind = 'text' | 'textarea' | 'markdown';

export interface FieldSpec {
  id: FieldId;
  label: string;
  kind: FieldKind;
  placeholder: string;
}

export interface Template {
  key: TemplateKey;
  name: string;
  /** Shown above the title on the sheet, e.g. "Report". */
  kicker: string;
  fields: readonly FieldSpec[];
}

export type TemplateKey = 'brand_guide' | 'report' | 'documentation' | 'onepager';

export type DocumentDraft = Record<FieldId, string>;

/** Footer line every new draft starts with. No licence is claimed: choosing a
 *  licence for Secure Pride's written work is the founder's decision
 *  (see DECISION-024), so the default states copyright only. */
export function defaultFooter(year: number): string {
  return `© ${year} Secure Pride`;
}

const TITLE = (placeholder: string): FieldSpec => ({ id: 'title', label: 'Document title', kind: 'text', placeholder });
const FOOTER: FieldSpec = {
  id: 'footer',
  label: 'Footer line',
  kind: 'text',
  placeholder: '© 2026 Secure Pride',
};

export const TEMPLATES: Readonly<Record<TemplateKey, Template>> = {
  brand_guide: {
    key: 'brand_guide',
    name: 'Brand guide',
    kicker: 'Guide',
    fields: [
      TITLE('Secure Pride brand voice guide'),
      { id: 'subtitle', label: 'Subtitle', kind: 'text', placeholder: 'Version and date' },
      { id: 'lead', label: 'Introduction', kind: 'textarea', placeholder: 'What this guide covers and who it is for.' },
      { id: 'body', label: 'Body (Markdown)', kind: 'markdown', placeholder: '## Section heading\n\nBody paragraph.' },
      FOOTER,
    ],
  },
  report: {
    key: 'report',
    name: 'Report or proposal',
    kicker: 'Report',
    fields: [
      TITLE('Project update'),
      { id: 'subtitle', label: 'Prepared for, and date', kind: 'text', placeholder: 'Prepared for the board · January 2027' },
      { id: 'lead', label: 'Summary', kind: 'textarea', placeholder: 'The finding or ask, in two or three sentences.' },
      { id: 'body', label: 'Report body (Markdown)', kind: 'markdown', placeholder: '## Background\n\nContext.' },
      FOOTER,
    ],
  },
  documentation: {
    key: 'documentation',
    name: 'Technical documentation',
    kicker: 'Documentation',
    fields: [
      TITLE('Setup guide'),
      { id: 'subtitle', label: 'Version and audience', kind: 'text', placeholder: 'v1.0 · For system administrators' },
      { id: 'lead', label: 'Overview', kind: 'textarea', placeholder: 'What this document covers.' },
      { id: 'body', label: 'Documentation body (Markdown)', kind: 'markdown', placeholder: '## Before you start\n\n- Item' },
      FOOTER,
    ],
  },
  onepager: {
    key: 'onepager',
    name: 'One-pager or fact sheet',
    kicker: 'Fact sheet',
    fields: [
      TITLE('Secure Pride at a glance'),
      { id: 'subtitle', label: 'Tagline', kind: 'text', placeholder: 'One line under the title' },
      { id: 'body', label: 'Content (Markdown)', kind: 'markdown', placeholder: '## What we do\n\nA short description.' },
      FOOTER,
    ],
  },
};

export const TEMPLATE_ORDER: readonly TemplateKey[] = ['brand_guide', 'report', 'documentation', 'onepager'];

export function isTemplateKey(value: string): value is TemplateKey {
  return (TEMPLATE_ORDER as readonly string[]).includes(value);
}

/** True when the template shows this field. */
export function templateHasField(template: Template, id: FieldId): boolean {
  return template.fields.some((field) => field.id === id);
}

/** Sample content for a first visit. It describes only what the live site
 *  says today; update it when the site changes. */
export const SAMPLE_DRAFT: Omit<DocumentDraft, 'footer'> = {
  title: 'Secure Pride brand voice guide',
  subtitle: 'Internal and partner reference',
  lead: 'This guide sets how Secure Pride speaks on the website, in documentation, in email and with partners.',
  body: `## Who we are talking to

Leaders of LGBTQ+ nonprofits, community centers, health clinics and mutual aid networks. They have a few minutes between meetings and need tools that respect their intelligence without demanding their expertise.

## Voice principles

### Calm confidence

We speak from competence, not alarm.

### Limits on the record

Every tool says what it cannot do, next to what it can.

✗ "Our scanner keeps your data safe." | ✓ "No match means no matching pattern was found."

---

## Website copy

[Headline]: Security infrastructure for people who cannot fail safely.

[Processing boundary]: The text scanner runs on Cloudflare. Use invented examples. Known-pattern checks cannot establish safety.

[Scanner engine]: Rust, compiled to WebAssembly, running on the Cloudflare Worker that serves the site.

[Contact]: Email \`hello@securepride.org\` without client records or sensitive details.`,
};
