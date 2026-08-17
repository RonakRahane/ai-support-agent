import { URL_PATTERN, type ResolvedWidget } from '../config';
import { setHTML } from '../html';
import type { AgentResponse } from '../transport';

export type Trust = Pick<ResolvedWidget, 'showSources' | 'showActivity'>;

export interface Step {
  // The same id in a live step and the final list, so one row is redrawn.
  id: string;
  label: string;
  kind: string;
  count: number;
}

export function readStep(raw: Record<string, unknown>): Step | null {
  const { id, label, kind, count } = raw;
  if (typeof label !== 'string' || !label || !['done', 'check', 'error'].includes(kind as string)) return null;
  return {
    id: typeof id === 'string' && id ? id.slice(0, 24) : label,
    label: label.slice(0, 160),
    kind: kind as string,
    count: typeof count === 'number' && count > 1 ? count : 1,
  };
}

// Check steps do not count, so a search plus its check is still one step.
export function multiStep(steps: Step[]): boolean {
  return steps.length > 1 && steps.reduce((n, step) => n + (step.kind === 'check' ? 0 : step.count), 0) > 1;
}

const PARCEL = '<path d="M6 1.2 1.6 3.6v4.8L6 10.8l4.4-2.4V3.6zM1.6 3.6 6 6l4.4-2.4M6 6v4.8"/>';
const PERSON = '<circle cx="6" cy="4" r="2.2"/><path d="M2 11a4 4 0 0 1 8 0"/>';
const ICON: Record<string, string> = {
  dot: '<circle cx="6" cy="6" r=".8"/>',
  docs: '<circle cx="5" cy="5" r="3.5"/><path d="m7.6 7.6 3 3"/>',
  order: PARCEL,
  products: PARCEL,
  record: PARCEL,
  account: PERSON,
  details: PERSON,
  history: '<path d="M2 2.5h8v6H5.5L3 10.5v-2H2z"/>',
  kb: '<path d="M3 1.5h4l2 2v7H3zM7 1.5v2h2"/>',
  check: '<path d="m2.5 6.5 2.2 2.2 4.8-5"/>',
  error: '<circle cx="6" cy="6" r="4.5"/><path d="M6 3.8v2.6m0 1.8v.1"/>',
};

function treeRow(doc: Document, text: string, icon: string, className: string, url: string): HTMLElement {
  const row = doc.createElement('li');
  row.className = className;
  setHTML(row, `<svg viewBox="0 0 12 12" aria-hidden="true">${ICON[icon] || ICON.dot}</svg>`);
  let body: HTMLElement;
  if (url) {
    const link = doc.createElement('a');
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    body = link;
  } else {
    body = doc.createElement('span');
  }
  body.textContent = text;
  row.appendChild(body);
  return row;
}

export function stepRow(doc: Document, step: Step): HTMLElement {
  return treeRow(doc, step.label, step.kind === 'done' ? step.id : step.kind, `sa-${step.kind}`, '');
}

export function tree(doc: Document, rows: HTMLElement[]): HTMLElement {
  const list = doc.createElement('ul');
  list.className = 'sa-tree';
  for (const row of rows) list.appendChild(row);
  return list;
}

function fold(doc: Document, summary: string, open: boolean, rows: HTMLElement[]) {
  const details = doc.createElement('details');
  details.open = open;
  const head = doc.createElement('summary');
  head.textContent = summary;
  details.append(head, tree(doc, rows));
  return details;
}

export function trailFor(doc: Document, steps: Step[], response: AgentResponse, ms: number, trust: Trust): HTMLElement | null {
  const kind = response.response_type;
  if (kind !== 'answer' && kind !== 'escalate') return null;
  const trail = doc.createElement('div');
  trail.className = 'sa-fin-trail';
  if (trust.showActivity && multiStep(steps)) {
    trail.appendChild(fold(doc, `Checked ${steps.length} things · ${(ms / 1000).toFixed(1)}s`, false,
      steps.map((step) => stepRow(doc, step))));
  }
  const sources = (trust.showSources ? response.citations || [] : []).filter((c) => c && typeof c.title === 'string' && c.title);
  if (sources.length) {
    trail.appendChild(fold(doc, `Sources (${sources.length})`, kind === 'escalate',
      sources.map((c) => treeRow(doc, c.title as string, c.kind === 'record' ? 'record' : 'kb', '',
        typeof c.url === 'string' && URL_PATTERN.test(c.url) ? c.url : ''))));
  }
  return trail.firstElementChild ? trail : null;
}
