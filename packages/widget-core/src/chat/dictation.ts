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
  let quiet: ReturnType<typeof setTimeout> | undefined;
  let retries = 0;

  const stop = (discard = false) => {
    if (!listening && !session) return;
    listening = false;
    clearTimeout(quiet);
    onListening(false);
    const current = session;
    if (discard) {
      session = null;
      current?.abort();
    } else {
      current?.stop();
    }
  };

  const hush = () => {
    clearTimeout(quiet);
    if (DICTATION_QUIET_MS > 0) quiet = setTimeout(() => stop(), DICTATION_QUIET_MS);
  };

  const listen = () => {
    if (!listening) return;
    const rec = new Recognition();
    session = rec;
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    heard = '';

    rec.onresult = (ev) => {
      if (session !== rec) return;
      let finalChunk = '';
      let interimChunk = '';
      for (let i = 0; i < ev.results.length; i++) {
        const item = ev.results[i];
        const text = item?.[0]?.transcript ?? '';
        if (item.isFinal !== false) finalChunk += text;
        else interimChunk += text;
      }
      heard = join(finalChunk, interimChunk).replace(/\s+/g, ' ');
      // maxlength does not apply to a value set from code.
      box.value = join(kept, heard).slice(0, 2000);
      onWrite();
      hush();
    };

    rec.onerror = (ev) => {
      if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') stop(true);
    };

    rec.onend = () => {
      if (session !== rec) return;
      kept = join(kept, heard);
      heard = '';
      if (listening) {
        listen();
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
        setTimeout(() => { if (listening) listen(); }, 80 * retries);
      } else {
        stop(true);
      }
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
      hush();
      listen();
    },
    stop,
  };
}
