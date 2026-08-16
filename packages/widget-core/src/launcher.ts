import type { ResolvedWidget } from './config';

// Unknown names return '' so a missing icon shows as a bug instead of a wrong glyph.
export function getIconSvg(icon: string, color: string): string {
  const attrs = `fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`;

  switch (icon) {
    case 'chat':
      return `<svg viewBox="0 0 24 24" ${attrs}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;
    case 'smiley':
      return `<svg viewBox="0 0 24 24" ${attrs}><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;
    case 'arrow-up':
      return `<svg viewBox="0 0 24 24" ${attrs}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;
    case 'grid':
      return `<svg viewBox="0 0 24 24" ${attrs}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>`;
    case 'lines':
      return `<svg viewBox="0 0 24 24" fill="${color}"><rect x="5" y="4" width="14" height="1.5" rx="0.5"/><rect x="5" y="8" width="14" height="1.5" rx="0.5"/><rect x="5" y="12" width="14" height="1.5" rx="0.5"/><rect x="5" y="16" width="14" height="1.5" rx="0.5"/><rect x="5" y="20" width="14" height="1.5" rx="0.5"/></svg>`;
    default:
      return '';
  }
}

export function motionQuery(): MediaQueryList | null {
  return typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : null;
}

// All four frames need the same commands and point count, or <animate> silently stops morphing.
const BLOB_FRAMES = [
  'M50 18C67.7 18 82 32.3 82 50C82 67.7 67.7 82 50 82C32.3 82 18 67.7 18 50C18 32.3 32.3 18 50 18Z',
  'M50 16C68.8 16 80.5 33.2 80.5 50C80.5 66.8 67.1 81 50 81C32.9 81 16.5 68.5 16.5 50C16.5 31.5 31.2 16 50 16Z',
  'M50 19.5C66.8 19.5 83.5 31.5 83.5 50C83.5 68.5 68.8 84 50 84C31.2 84 19 67.1 19 50C19 32.9 33.2 19.5 50 19.5Z',
  'M50 17C68.2 17 82.5 32.1 82.5 50C82.5 67.9 66.8 80.5 50 80.5C33.2 80.5 17 68.2 17 50C17 31.8 31.8 17 50 17Z',
] as const;

const BLINK = '<animate attributeName="ry" dur="7s" repeatCount="indefinite"'
  + ' keyTimes="0;0.93;0.955;0.98;1" values="7.5;7.5;0.6;7.5;7.5" calcMode="linear"/>';

export function blobSvg(design: ResolvedWidget): string {
  const morph = `<animate attributeName="d" dur="14s" repeatCount="indefinite"`
    + ` calcMode="spline" keyTimes="0;0.25;0.5;0.75;1"`
    + ` keySplines="0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1;0.45 0 0.55 1"`
    + ` values="${BLOB_FRAMES.join(';')};${BLOB_FRAMES[0]}"/>`;

  return `
    <div id="sa-widget-bubble-inner">
      <svg id="sa-widget-blob-svg" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <defs>
          <radialGradient id="sa-blob-grad" cx="50%" cy="38%" r="60%" fx="42%" fy="30%">
            <stop offset="0%" stop-color="${design.color2}"/>
            <stop offset="55%" stop-color="${design.color1}"/>
            <stop offset="100%" stop-color="${design.color1}" stop-opacity="0.88"/>
          </radialGradient>
          <filter id="sa-blob-soften" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur in="SourceGraphic" stdDeviation="1.4"/>
          </filter>
        </defs>
        <path id="sa-widget-blob-body" fill="url(#sa-blob-grad)" filter="url(#sa-blob-soften)"
              d="${BLOB_FRAMES[0]}">${morph}</path>
        <g id="sa-widget-blob-face">
          <ellipse class="sa-blob-eye" cx="41" cy="47" rx="5.5" ry="7.5" fill="#fff">${BLINK}</ellipse>
          <ellipse class="sa-blob-eye" cx="59" cy="47" rx="5.5" ry="7.5" fill="#fff">${BLINK}</ellipse>
          <path d="M43.5 61Q50 66.5 56.5 61" stroke="#fff" stroke-width="2.4"
                stroke-linecap="round" fill="none" opacity="0.95"/>
        </g>
      </svg>
    </div>
  `;
}

// CSS cannot stop SMIL <animate>, so reduced motion pauses the SVG clock at its first frame.
export function governBlobMotion(bubble: HTMLElement): void {
  const svg = bubble.querySelector('#sa-widget-blob-svg') as SVGSVGElement | null;
  if (!svg?.pauseAnimations) return;

  const apply = (still: boolean) => {
    if (still) {
      svg.setCurrentTime(0);
      svg.pauseAnimations();
    } else {
      svg.unpauseAnimations();
    }
  };

  const mq = motionQuery();
  apply(mq?.matches === true);
  mq?.addEventListener?.('change', (e) => apply(e.matches));
}

export function animateBlobFace(doc: Document, bubble: HTMLElement): void {
  const win = doc.defaultView ?? window;
  const face = bubble.querySelector('#sa-widget-blob-face');
  if (!face) return;

  const MAX_MOVE = 3.5;
  const clamp = (n: number) => Math.max(-MAX_MOVE, Math.min(MAX_MOVE, n));
  const look = (dx: number, dy: number) =>
    face.setAttribute('transform', `translate(${clamp(dx).toFixed(2)}, ${clamp(dy).toFixed(2)})`);

  const mq = motionQuery();
  const still = () => mq?.matches === true;

  const isTouch = 'ontouchstart' in win || win.navigator.maxTouchPoints > 0;

  if (!isTouch) {
    doc.addEventListener('mousemove', (e: MouseEvent) => {
      if (still()) return;
      const rect = bubble.getBoundingClientRect();
      const dx = (e.clientX - (rect.left + rect.width / 2)) / (win.innerWidth / 2);
      const dy = (e.clientY - (rect.top + rect.height / 2)) / (win.innerHeight / 2);
      look(dx * MAX_MOVE, dy * MAX_MOVE);
    });
    return;
  }

  let phaseX = Math.random() * Math.PI * 2;
  let phaseY = Math.random() * Math.PI * 2;
  let running = false;

  const drift = () => {
    if (still()) {
      running = false;
      return;
    }
    phaseX += 0.008;
    phaseY += 0.006;
    look(
      Math.sin(phaseX) * MAX_MOVE * 0.7 + Math.sin(phaseX * 2.3) * MAX_MOVE * 0.3,
      Math.cos(phaseY) * MAX_MOVE * 0.5 + Math.sin(phaseY * 1.7) * MAX_MOVE * 0.2,
    );
    win.requestAnimationFrame(drift);
  };

  const start = () => {
    if (running || still()) return;
    running = true;
    win.requestAnimationFrame(drift);
  };

  start();
  mq?.addEventListener?.('change', start);
}
