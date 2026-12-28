/**
 * Published research papers. One entry per paper; the research index, the
 * paper page and the PDF link all read from here. The Markdown file named in
 * `current` is the paper of record (docs/research/<slug>/). Earlier versions
 * stay beside it unchanged; see DECISION-024.
 */

const SOURCE = 'https://github.com/Secure-Pride/secure-pride/blob/main/docs/research';
const HISTORY = 'https://github.com/Secure-Pride/secure-pride/commits/main/docs/research';

export interface PaperVersion {
  readonly version: string;
  /** ISO date the version was finished. */
  readonly date: string;
  readonly note: string;
}

export interface Paper {
  readonly slug: string;
  readonly title: string;
  readonly subtitle: string;
  readonly kind: string;
  readonly summary: string;
  /** Newest first. The first entry is the version on the site and in the PDF. */
  readonly versions: readonly PaperVersion[];
  /** Served from public/; the file name carries no version number. */
  readonly pdf: string;
}

export const PAPERS: readonly Paper[] = [
  {
    slug: 'full-duplex',
    title: 'Full Duplex',
    subtitle: 'AI uplift on the floor, for attackers and for the organizations they target',
    kind: 'Working paper',
    summary:
      'AI helps beginners most at the first steps of an attack, and small civil-society organizations are most exposed there. This paper proposes a one-day course with pride-locks and a three-arm trial to test whether a non-expert’s fixes still hold 30 days later.',
    versions: [
      { version: '0.3.0', date: '2026-12-24', note: 'Working paper released for comment. pride-locks facts re-checked.' },
      { version: '0.2.0', date: '2026-12-14', note: 'Strict editorial pass to white paper conventions.' },
      { version: '0.1.0', date: '2026-12-11', note: 'First draft.' },
    ],
    pdf: '/research/full-duplex/secure-pride-full-duplex.pdf',
  },
];

export const sourceUrl = (paper: Paper, version: string) => `${SOURCE}/${paper.slug}/v${version}.md`;
export const historyUrl = (paper: Paper) => `${HISTORY}/${paper.slug}`;
export const currentVersion = (paper: Paper) => paper.versions[0];

/** "24 December 2026" from "2026-12-24", without depending on the build's time zone. */
export function longDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  return `${d} ${months[m - 1]} ${y}`;
}

export function paperFor(slug: string): Paper {
  const paper = PAPERS.find((p) => p.slug === slug);
  if (!paper) throw new Error(`No paper ${slug} in src/lib/research/papers.ts`);
  return paper;
}
