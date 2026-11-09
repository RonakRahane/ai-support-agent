import { setHTML } from '../html';
import { multiStep, stepRow, tree, type Step } from './trail';

export interface Working {
  el: HTMLElement;
  line: HTMLElement;
  say(status: string): void;
  step(step: Step): void;
  // Returns the turn's length in milliseconds.
  stop(): number;
}

const DEFAULT_STATUS = 'Looking into this for you';

const PROGRESSION: readonly (readonly [number, string])[] = [
  [0, DEFAULT_STATUS],
  [4, 'Checking our store details and policies'],
  [7, 'Reviewing the details to make sure everything is accurate'],
  [10, 'Almost ready with your answer'],
];

function statusFor(seconds: number, serverStatus: string | null, serverAt: number): string {
  if (serverStatus && seconds - serverAt < 4) return serverStatus;
  let chosen = DEFAULT_STATUS;
  for (const [threshold, msg] of PROGRESSION) {
    if (seconds >= threshold) chosen = msg;
  }
  return chosen;
}

export function createWorking(doc: Document, announce: (text: string) => void): Working {
  const el = doc.createElement('div');
  el.className = 'sa-fin-work';
  const line = doc.createElement('div');
  line.className = 'sa-fin-working';
  const dots = doc.createElement('span');
  dots.className = 'sa-mx';
  dots.setAttribute('aria-hidden', 'true');
  setHTML(dots, '<i></i>'.repeat(9));
  const text = doc.createElement('span');
  line.append(dots, text);
  el.appendChild(line);

  // Hidden from screen readers: the status line already announces the progress.
  const list = tree(doc, []);
  list.setAttribute('aria-hidden', 'true');
  const rows = new Map<string, [Step, HTMLElement]>();

  const started = Date.now();
  let serverStatus: string | null = null;
  let serverAt = 0;
  let lastAnnounced = '';

  text.textContent = DEFAULT_STATUS;

  const tick = () => {
    const s = Math.floor((Date.now() - started) / 1000);
    const current = statusFor(s, serverStatus, serverAt);
    if (text.textContent !== current) {
      text.textContent = current;
      if (lastAnnounced !== current) {
        lastAnnounced = current;
        announce(current);
      }
    }
  };
  // unref lets the Node tests exit; browsers have no unref.
  const timer = setInterval(tick, 1000) as unknown as { unref?: () => void };
  timer.unref?.();

  return {
    el,
    line,
    say(status) {
      const words = status.replace(/…$/, '');
      if (!words) return;
      serverStatus = words;
      serverAt = Math.floor((Date.now() - started) / 1000);
      text.textContent = words;
      tick();
      if (lastAnnounced !== words) {
        lastAnnounced = words;
        announce(words);
      }
    },
    step(next) {
      const row = stepRow(doc, next);
      const had = rows.get(next.id);
      if (had) had[1].replaceWith(row);
      else list.appendChild(row);
      rows.set(next.id, [next, row]);
      if (!list.parentElement && multiStep([...rows.values()].map(([step]) => step))) el.appendChild(list);
    },
    stop() {
      clearInterval(timer as unknown as number);
      return Date.now() - started;
    },
  };
}
