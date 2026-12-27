/**
 * The Secure Pride heart-lock shield, for React.
 *
 * Geometry and colours are copied verbatim from
 * src/components/site/BrandMark.astro (canonical per DECISION-010). That
 * component is Astro-only, so the Document Engine carries this copy; if the
 * mark ever changes, change both. Never animate, glow, rotate, or overlay
 * text on the mark.
 */
import { useId } from 'react';

interface Props {
  size: number;
  /** Decorative when the wordmark sits beside it. */
  decorative?: boolean;
}

export default function DocumentMark({ size, decorative = true }: Props) {
  const raw = useId();
  const id = (name: string) => `dm-${raw.replace(/:/g, '')}-${name}`;
  const url = (name: string) => `url(#${id(name)})`;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="4 3 24 28"
      width={size}
      height={size}
      role={decorative ? undefined : 'img'}
      aria-hidden={decorative ? true : undefined}
      aria-label={decorative ? undefined : 'Secure Pride — Heart-Lock Shield'}
      focusable="false"
    >
      <defs>
        <linearGradient id={id('brass')} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#e2b25b" />
          <stop offset="100%" stopColor="#6a4a1c" />
        </linearGradient>
        <linearGradient id={id('prism')} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#c81e6c" />
          <stop offset="50%" stopColor="#8b2ecc" />
          <stop offset="100%" stopColor="#0fb5c9" />
        </linearGradient>
      </defs>
      <path
        d="M16 4 L5 8 V16 c0 7 5 13 11 14 c6-1 11-7 11-14 V8 Z"
        fill="#2a1c08"
        stroke={url('brass')}
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
      <path d="M13 14 V12.5 a3 3 0 0 1 6 0 V14" fill="none" stroke={url('brass')} strokeWidth="1.6" strokeLinecap="round" />
      <path
        d="M16 24 C 16 24, 10 20, 10 15.5 C 10 13.2, 11.8 12, 13.3 12 C 14.4 12, 15.3 12.6, 16 13.6 C 16.7 12.6, 17.6 12, 18.7 12 C 20.2 12, 22 13.2, 22 15.5 C 22 20, 16 24, 16 24 Z"
        fill={url('brass')}
      />
      <circle cx="16" cy="17" r="1.1" fill="#0a0604" />
      <rect x="15.5" y="17.3" width="1" height="2.6" fill="#0a0604" />
      <path d="M7 21 Q 16 27 25 21" fill="none" stroke={url('prism')} strokeWidth="0.9" strokeLinecap="round" opacity="0.95" />
    </svg>
  );
}
