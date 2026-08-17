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
  const time = doc.createElement('span');
  line.append(dots, text, time);
  el.appendChild(line);

  // Hidden from screen readers: the status line already announces the progress.
  const list = tree(doc, []);
  list.setAttribute('aria-hidden', 'true');
  const rows = new Map<string, [Step, HTMLElement]>();

  const started = Date.now();
  const tick = () => {
    const s = Math.floor((Date.now() - started) / 1000);
    time.textContent = s ? `${text.textContent ? ' · ' : ''}${s}s` : '';
  };
  // unref lets the Node tests exit; browsers have no unref.
  const timer = setInterval(tick, 1000) as unknown as { unref?: () => void };
  timer.unref?.();

  return {
    el,
    line,
    say(status) {
      const words = status.replace(/…$/, '');
      if (!words || words === text.textContent) return;
      text.textContent = words;
      tick();
      announce(words);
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
