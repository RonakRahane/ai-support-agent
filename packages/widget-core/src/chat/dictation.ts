export interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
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

// Stops after this much silence so the mic is not left open.
export const DICTATION_QUIET_MS = 8000;

// Errors a retry would only repeat (Brave has the API but no speech service behind it).
const FATAL = new Set(['not-allowed', 'service-not-allowed', 'audio-capture', 'network', 'language-not-supported']);

const join = (a: string, b: string) => [a.trim(), b.trim()].filter(Boolean).join(' ');

export function createDictation(
  Recognition: RecognitionCtor,
  box: HTMLTextAreaElement,
  lang: string,
  onListening: (on: boolean) => void,
  onWrite: () => void,
): Dictation {
  let listening = false;
  let session: SpeechRecognitionLike | null = null;
  let kept = '';
  let quiet: ReturnType<typeof setTimeout> | undefined;

  const stop = (discard = false) => {
    if (!listening) return;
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
    quiet = setTimeout(() => stop(), DICTATION_QUIET_MS);
  };

  // Browsers end sessions at pauses (Chrome on Android after every phrase), so restart while still listening.
  const listen = () => {
    const rec = new Recognition();
    session = rec;
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    let heard = '';
    rec.onresult = (ev) => {
      if (session !== rec) return;
      // Chrome starts later phrases with a space, so spaces are collapsed after joining.
      heard = Array.from(ev.results).map((r) => r[0]?.transcript ?? '').join(' ').replace(/\s+/g, ' ');
      // maxlength does not apply to a value set from code.
      box.value = join(kept, heard).slice(0, 2000);
      onWrite();
      hush();
    };
    rec.onerror = (ev) => { if (FATAL.has(ev.error)) stop(); };
    rec.onend = () => {
      if (session !== rec) return;
      kept = join(kept, heard);
      if (listening) {
        listen();
        return;
      }
      session = null;
      box.focus();
    };
    try {
      rec.start();
    } catch {
      stop(true);
    }
  };

  return {
    toggle() {
      if (listening) {
        stop();
        return;
      }
      listening = true;
      kept = box.value;
      onListening(true);
      hush();
      listen();
    },
    stop,
  };
}
