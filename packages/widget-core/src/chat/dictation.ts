export interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null;
  onend: (() => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

export type RecognitionCtor = new () => SpeechRecognitionLike;

export interface Dictation {
  toggle(): void;
  // discard drops words still being recognised.
  stop(discard?: boolean): void;
}

// Safety fallback timeout so a forgotten mic is not left open indefinitely (e.g. overnight).
export const DICTATION_QUIET_MS = 60000;

const join = (a: string, b: string) => [a.trim(), b.trim()].filter(Boolean).join(' ');

export function createDictation(
  Recognition: RecognitionCtor,
  box: HTMLTextAreaElement | HTMLInputElement,
  lang: string,
  onListening: (on: boolean) => void,
  onWrite: () => void,
): Dictation {
  let listening = false;
  let session: SpeechRecognitionLike | null = null;
  let kept = '';
  let heard = '';
  let quiet: any;
  let retries = 0;
  let timer: any;

  const stop = (discard = false) => {
    if (!listening && !session) return;
    listening = false;
    clearTimeout(quiet);
    clearTimeout(timer);
    onListening(false);
    const current = session;
    if (discard) {
      session = null;
      current?.abort();
    } else current?.stop();
  };

  const hush = () => {
    clearTimeout(quiet);
    if (DICTATION_QUIET_MS > 0) quiet = setTimeout(() => stop(), DICTATION_QUIET_MS);
  };

  const listen = () => {
    if (!listening) return;
    hush();
    if (session) {
      session.onresult = null;
      try { session.abort(); } catch {}
    }
    const rec = new Recognition();
    session = rec;
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    heard = '';

    rec.onresult = (ev) => {
      if (session !== rec) return;
      let fin = '';
      let mid = '';
      for (let i = 0; i < ev.results.length; i++) {
        const r = ev.results[i];
        const t = (r?.[0]?.transcript || '').trim();
        if (t) {
          if (!r || r.isFinal !== false) fin = join(fin, t);
          else mid = join(mid, t);
        }
      }
      heard = join(fin, mid);
      // maxlength does not apply to a value set from code.
      box.value = join(kept, heard).slice(0, 2000);
      onWrite();
      hush();
    };

    rec.onerror = (e) => {
      if (/not-allowed/.test(e.error)) stop(true);
    };

    rec.onend = () => {
      if (session !== rec) return;
      kept = join(kept, heard);
      heard = '';
      if (listening) {
        timer = setTimeout(listen, 250);
        return;
      }
      session = null;
      box.focus();
    };

    try {
      rec.start();
      retries = 0;
    } catch {
      if (listening && retries < 8) {
        retries++;
        timer = setTimeout(listen, 200 * retries);
      } else stop(true);
    }
  };

  return {
    toggle() {
      if (listening) {
        stop();
        return;
      }
      listening = true;
      retries = 0;
      kept = box.value;
      heard = '';
      onListening(true);
      listen();
    },
    stop,
  };
}

export function wireDictation(
  panel: HTMLElement,
  box: HTMLTextAreaElement | HTMLInputElement,
  onWrite: () => void,
  onClick?: () => void,
): Dictation | null {
  const mic = panel.querySelector('.sa-sb-mic') as HTMLButtonElement | null;
  const speech = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  const Recognition = speech.SpeechRecognition || speech.webkitSpeechRecognition;
  const dictation = mic && Recognition
    ? createDictation(Recognition, box, navigator.language || 'en-US', (on) => mic.classList.toggle('listening', on), onWrite)
    : null;
  if (mic && dictation) {
    mic.addEventListener('click', (e) => {
      e.stopPropagation();
      onClick?.();
      dictation.toggle();
    });
    box.addEventListener('input', (e) => {
      if (e.isTrusted) dictation.stop(false);
    });
  } else {
    mic?.remove();
  }
  return dictation;
}
