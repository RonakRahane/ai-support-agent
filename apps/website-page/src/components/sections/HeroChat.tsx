"use client";

import { useEffect, useRef, useState } from "react";
import { cx } from "../ui/Primitives";
import { Dots, Icon, type IconName } from "../bento/pieces";

const QUESTION =
  "Is the Ridge rain jacket fully waterproof? And do you have it in a medium?";
const ANSWER =
  "Yes. The Ridge rain jacket is fully waterproof, with taped seams and a 10,000 mm rating. A medium is in stock in Olive and Navy, at $128. Black is sold out in medium right now.";
const WORDS = ANSWER.split(" ");

// The widget's real wording for phases, steps and sources.
const TYPE_START = 250;
const CHAR_MS = 22;
const SEND = TYPE_START + QUESTION.length * CHAR_MS + 250;
const WORK = SEND + 300;
const PHASES: [number, string][] = [
  [WORK, "Reading your question"],
  [WORK + 600, "Searching the help docs"],
  [WORK + 1500, "Looking up products"],
  [WORK + 2500, "Checking the answer"],
  [WORK + 3600, "Making sure the sources agree"],
];
const STEPS = [
  "Searched the help docs · 2 matches",
  "Checked price and stock for Ridge rain jacket",
  "Verified against 2 sources",
];
const STEP_AT = [WORK + 1350, WORK + 2400, WORK + 4100];
const STREAM = WORK + 2550;
const WORD_MS = 32;
const DONE = WORK + 4300;
const SOURCES = DONE + 300;
const END = SOURCES + 500;
// The summary line reads 2.8s, so the working clock is scaled to land on it.
const SECONDS = 2.8;
const SUMMARY = `Checked ${STEPS.length} things · ${SECONDS}s`;

type Source = {
  id: string;
  icon: IconName;
  label: string;
  kind: string;
  quote?: string;
  rows?: [string, string][];
};

const SOURCE_LIST: Source[] = [
  {
    id: "guide",
    icon: "doc",
    label: "Ridge rain jacket — care and fabric",
    kind: "Document · Product guide.pdf",
    quote:
      "Fully waterproof to 10,000 mm, with taped seams throughout. Machine wash cold and hang to dry.",
  },
  {
    id: "stock",
    icon: "store",
    label: "Ridge rain jacket (live store data)",
    kind: "Read from Shopify just now · read only",
    rows: [
      ["Price", "$128"],
      ["Medium · Olive", "In stock"],
      ["Medium · Navy", "In stock"],
      ["Medium · Black", "Sold out"],
    ],
  },
];

const ENTER = "animate-[seqIn_420ms_var(--ease-out-quint)_both]";
// Mono lines set their own size: the page's .m1/.m2 classes are unlayered and would beat these.
const MONO =
  "font-mono text-[12px] leading-[1.5] tracking-[-0.01em] sm:text-[13px]";
const MONO_SMALL =
  "font-mono text-[11px] leading-[1.5] tracking-[-0.01em] sm:text-[12px]";
const BUBBLE = "text-[15px] leading-[1.5] sm:text-[17px]";

export function HeroChat() {
  const ref = useRef<HTMLDivElement | null>(null);
  const [phase, setPhase] = useState<"pending" | "playing" | "done">("pending");
  const [t, setT] = useState(0);
  const [stepsOpen, setStepsOpen] = useState(false);
  const [openSource, setOpenSource] = useState<string | null>(null);
  // The panel keeps the last opened source, so its content stays while it slides shut.
  const [panelSource, setPanelSource] = useState<string | null>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    let raf = 0;
    let cancelled = false;
    let io: IntersectionObserver | null = null;

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      raf = requestAnimationFrame(() => setPhase("done"));
      return () => cancelAnimationFrame(raf);
    }

    const play = () => {
      let start = 0;
      let last = 0;
      setPhase("playing");
      const frame = (now: number) => {
        if (cancelled) return;
        if (!start) start = now;
        const elapsed = now - start;
        if (elapsed >= END) {
          setPhase("done");
          return;
        }
        if (now - last > 32) {
          last = now;
          setT(elapsed);
        }
        raf = requestAnimationFrame(frame);
      };
      raf = requestAnimationFrame(frame);
    };

    const watch = () => {
      io = new IntersectionObserver(
        (entries) => {
          if (entries.some((e) => e.isIntersecting)) {
            io?.disconnect();
            play();
          }
        },
        { threshold: 0.35 },
      );
      io.observe(node);
    };

    // On a first visit the intro covers the page, so start watching once it has lifted.
    if (document.documentElement.dataset.intro === "playing") {
      window.addEventListener("qwesto:intro-done", watch, { once: true });
    } else {
      watch();
    }

    return () => {
      cancelled = true;
      io?.disconnect();
      cancelAnimationFrame(raf);
      window.removeEventListener("qwesto:intro-done", watch);
    };
  }, []);

  const playing = phase === "playing";

  return (
    <div
      ref={ref}
      role="group"
      aria-label="Example conversation"
      data-state={phase}
      className="hero-chat mx-auto grid w-full max-w-[760px]"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          setOpenSource(null);
          setStepsOpen(false);
        }
      }}
    >
      {/* An invisible copy of the finished chat holds the height, so the live chat grows without moving the page. */}
      <div aria-hidden inert className="invisible [grid-area:1/1]">
        <Conversation now={Infinity} playing={false} />
      </div>
      <div className="self-end [grid-area:1/1]">
        <Conversation
          now={playing ? t : Infinity}
          playing={playing}
          stepsOpen={stepsOpen}
          onSteps={() => setStepsOpen((v) => !v)}
          openSource={openSource}
          panelSource={panelSource}
          onSource={(id) => {
            setPanelSource(id);
            setOpenSource((v) => (v === id ? null : id));
          }}
          onClose={() => setOpenSource(null)}
        />
      </div>
    </div>
  );
}

function Conversation({
  now,
  playing,
  stepsOpen = false,
  onSteps,
  openSource = null,
  panelSource = null,
  onSource,
  onClose,
}: {
  now: number;
  playing: boolean;
  stepsOpen?: boolean;
  onSteps?: () => void;
  openSource?: string | null;
  panelSource?: string | null;
  onSource?: (id: string) => void;
  onClose?: () => void;
}) {
  const typing = playing && now < SEND;
  const question = typing
    ? QUESTION.slice(0, Math.max(1, Math.floor((now - TYPE_START) / CHAR_MS)))
    : QUESTION;
  const working = playing && now >= WORK && now < DONE;
  const done = now >= DONE;
  const label = PHASES.filter(([at]) => now >= at).at(-1)?.[1] ?? "";
  const seconds = Math.floor(((now - WORK) / (DONE - WORK)) * SECONDS);
  const words = done
    ? WORDS.length
    : Math.max(0, Math.min(WORDS.length, Math.floor((now - STREAM) / WORD_MS)));
  const panel = SOURCE_LIST.find((s) => s.id === panelSource) ?? null;
  const live = Boolean(onSteps);

  return (
    <div className="flex flex-col gap-3 sm:gap-3.5">
      {(!playing || now >= TYPE_START) && (
        <div className="flex justify-end">
          <p
            className={cx(
              "max-w-[86%] rounded-[26px] border border-white/70 bg-[rgba(29,26,22,0.2)] px-5 py-3 text-white backdrop-blur-[2px] sm:rounded-[30px] sm:px-6 sm:py-3.5",
              BUBBLE,
              playing && ENTER,
            )}
          >
            {question}
            {typing && (
              <span className="ml-px inline-block h-[1em] w-px translate-y-[2px] animate-pulse bg-white" />
            )}
          </p>
        </div>
      )}

      {working && (
        <div className="flex flex-col gap-1.5 pl-1">
          <p className={cx("flex items-center gap-2.5 text-ink-80", MONO)}>
            <Dots className="text-ink" />
            {label}
            {seconds >= 1 ? ` · ${seconds}s` : ""}
          </p>
          {STEPS.map((text, i) =>
            now >= STEP_AT[i] ? (
              <p
                key={text}
                className={cx(
                  "flex items-center gap-2 text-ink-70",
                  MONO_SMALL,
                  ENTER,
                )}
              >
                <Icon name="check" className="h-3 w-3 text-pass" />
                {text}
              </p>
            ) : null,
          )}
        </div>
      )}

      {done && (
        <div className="flex flex-col items-start gap-2 pl-1">
          <button
            type="button"
            disabled={!live || playing}
            aria-expanded={stepsOpen}
            aria-controls={live ? "hero-chat-steps" : undefined}
            onClick={onSteps}
            className={cx(
              "flex items-center gap-2 rounded-full text-ink-80 transition-colors hover:text-ink",
              MONO,
            )}
          >
            <span className="text-pass">&gt;</span>
            {SUMMARY}
            <Icon
              name="chevron"
              className={cx(
                "h-2.5 w-2.5 transition-transform duration-200",
                stepsOpen ? "-rotate-90" : "rotate-90",
              )}
            />
          </button>
          {/* Rendered in the invisible copy too, so both layers keep the same gaps and height. */}
          <div
            id={live ? "hero-chat-steps" : undefined}
            className={cx(
              "grid w-full transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
              stepsOpen
                ? "grid-rows-[1fr] opacity-100"
                : "grid-rows-[0fr] opacity-0",
            )}
          >
            <div className="overflow-hidden" inert={!stepsOpen}>
              <ol className="flex max-w-[480px] flex-col gap-2 rounded-[18px] bg-surface/95 px-4 py-3 lift-2 sm:px-5 sm:py-3.5">
                {STEPS.map((text) => (
                  <li
                    key={text}
                    className={cx(
                      "flex items-center gap-2 text-ink-70",
                      MONO_SMALL,
                    )}
                  >
                    <Icon name="check" className="h-3 w-3 text-pass" />
                    {text}
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      )}

      {words > 0 && (
        <div className="flex justify-start">
          <p
            className={cx(
              "max-w-[92%] rounded-[26px] bg-white px-5 py-3.5 shadow-[0_12px_32px_-14px_rgba(29,26,22,0.45)] transition-colors duration-300 sm:rounded-[30px] sm:px-6 sm:py-4",
              BUBBLE,
              done ? "text-ink" : "text-ink/45",
            )}
          >
            {WORDS.slice(0, words).join(" ")}
          </p>
        </div>
      )}

      {now >= SOURCES && (
        <div
          className={cx("flex flex-col items-start gap-2.5", playing && ENTER)}
        >
          <p className={cx("pl-1 text-ink-70", MONO_SMALL)}>
            Sources ({SOURCE_LIST.length})
          </p>
          <div className="flex flex-wrap gap-2 sm:gap-2.5">
            {SOURCE_LIST.map((s) => (
              <button
                key={s.id}
                type="button"
                disabled={!live || playing}
                aria-expanded={openSource === s.id}
                aria-controls={live ? "hero-chat-source" : undefined}
                onClick={() => onSource?.(s.id)}
                className={cx(
                  "inline-flex items-center gap-2.5 rounded-full bg-white py-1.5 pr-4 pl-1.5 text-left text-[13.5px] text-ink shadow-[0_10px_28px_-14px_rgba(29,26,22,0.5)] transition-shadow sm:gap-3 sm:py-[7px] sm:pr-5 sm:pl-[7px] sm:text-[15px]",
                  openSource === s.id
                    ? "ring-2 ring-ink"
                    : "hover:ring-1 hover:ring-[rgba(38,38,38,0.25)]",
                )}
              >
                <span className="grid h-[26px] w-[26px] shrink-0 place-items-center rounded-full bg-cite text-white sm:h-[30px] sm:w-[30px]">
                  <Icon
                    name={s.icon}
                    className="h-[13px] w-[13px] sm:h-[14px] sm:w-[14px]"
                  />
                </span>
                {s.label}
              </button>
            ))}
          </div>

          <div
            id={live ? "hero-chat-source" : undefined}
            className={cx(
              "grid w-full transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
              openSource
                ? "grid-rows-[1fr] opacity-100"
                : "grid-rows-[0fr] opacity-0",
            )}
          >
            <div className="overflow-hidden" inert={!openSource}>
              {panel && (
                <div className="max-w-[540px] rounded-[18px] bg-surface px-4 py-3.5 lift-2 sm:px-5 sm:py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[14px] font-medium text-ink sm:text-[15px]">
                        {panel.label}
                      </p>
                      <p className={cx("mt-0.5 text-ink-55", MONO_SMALL)}>
                        {panel.kind}
                      </p>
                    </div>
                    <button
                      type="button"
                      aria-label="Close source"
                      onClick={onClose}
                      className="grid h-7 w-7 shrink-0 place-items-center rounded-full text-ink-55 transition-colors hover:bg-paper-2 hover:text-ink"
                    >
                      <svg
                        viewBox="0 0 10 10"
                        className="h-2.5 w-2.5"
                        aria-hidden
                      >
                        <path
                          d="M2 2 8 8M8 2 2 8"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinecap="round"
                        />
                      </svg>
                    </button>
                  </div>
                  {panel.quote && (
                    <p className="mt-3 border-l-2 border-cite/40 pl-3 text-[13.5px] leading-[1.55] text-ink-80 sm:text-[14.5px]">
                      &ldquo;{panel.quote}&rdquo;
                    </p>
                  )}
                  {panel.rows && (
                    <dl className="mt-3 flex flex-col gap-1.5">
                      {panel.rows.map(([k, v]) => (
                        <div
                          key={k}
                          className={cx(
                            "flex items-baseline justify-between gap-4",
                            MONO_SMALL,
                          )}
                        >
                          <dt className="text-ink-55">{k}</dt>
                          <dd
                            className={
                              v === "Sold out" ? "text-hold" : "text-ink-80"
                            }
                          >
                            {v}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
